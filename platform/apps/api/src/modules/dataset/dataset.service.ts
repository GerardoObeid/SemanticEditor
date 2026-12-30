import { Injectable, HttpException } from "@nestjs/common";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import type {
  DatasetCatalog,
  DatasetDocument,
  DatasetDocumentSummary,
  DatasetStats,
  Guidelines,
} from "@semproj/contracts";

// Read-only access to the dataset bundle built by platform/tools/build_dataset_bundle.py.
// The file is read once, on the first request. Nothing here writes to it.
interface Bundle extends DatasetCatalog {
  documents: DatasetDocument[];
}

@Injectable()
export class DatasetService {
  private bundle?: Bundle;
  private guidelinesBundle?: Guidelines;
  private expansionIndex?: DatasetDocumentSummary[];
  private stats?: DatasetStats;

  // The model-output documents (not reviewed) live as one file each, beside the bundle.
  private dataDir(): string {
    return process.env.DATASET_DATA_DIR ?? join(process.cwd(), "data");
  }

  expansion(): { documents: DatasetDocumentSummary[] } {
    if (!this.expansionIndex) {
      try {
        this.expansionIndex = JSON.parse(
          readFileSync(join(this.dataDir(), "expansion", "index.json"), "utf8"),
        ) as DatasetDocumentSummary[];
      } catch {
        throw new HttpException(
          { code: "DATASET_UNAVAILABLE", message: "The model-output documents are not built yet" },
          503,
        );
      }
    }
    return { documents: this.expansionIndex };
  }

  statistics(): DatasetStats {
    if (!this.stats) {
      try {
        this.stats = JSON.parse(
          readFileSync(join(this.dataDir(), "dataset-stats.json"), "utf8"),
        ) as DatasetStats;
      } catch {
        throw new HttpException(
          { code: "DATASET_UNAVAILABLE", message: "The dataset statistics are not built yet" },
          503,
        );
      }
    }
    return this.stats;
  }

  private load(): Bundle {
    if (!this.bundle) {
      const path = process.env.DATASET_BUNDLE ?? join(process.cwd(), "data", "dataset-bundle.json");
      try {
        this.bundle = JSON.parse(readFileSync(path, "utf8")) as Bundle;
      } catch {
        throw new HttpException(
          { code: "DATASET_UNAVAILABLE", message: "The dataset bundle is not built yet" },
          503,
        );
      }
    }
    return this.bundle;
  }

  // One sentence as it is in the data now (reviewed or model-output): its graph and the tokens its
  // alignment counts. The "To check" list compares the graph's md5 with the one a suspect was raised on.
  private sentenceCache = new Map<
    string,
    Map<string, { penman: string | null; tokens: string[] | null }>
  >();
  sentenceInfo(
    docId: string,
    sentenceId: string,
  ): { penman: string | null; tokens: string[] | null } | null {
    let doc = this.sentenceCache.get(docId);
    if (!doc) {
      doc = new Map();
      try {
        const found = this.document(docId);
        for (const sentence of found.sentences) {
          doc.set(sentence.uid, {
            penman: sentence.penman ?? null,
            tokens: sentence.tokens ?? null,
          });
        }
      } catch {
        // an unknown document: no sentence
      }
      this.sentenceCache.set(docId, doc);
    }
    return doc.get(sentenceId) ?? null;
  }

  sentenceGraph(docId: string, sentenceId: string): string | null {
    return this.sentenceInfo(docId, sentenceId)?.penman ?? null;
  }

  // The document-level annotation of a document, or null.
  documentAnnotation(docId: string): Record<string, unknown> | null {
    try {
      return (this.document(docId).docLevel?.annotation as Record<string, unknown>) ?? null;
    } catch {
      return null;
    }
  }

  catalog(): DatasetCatalog {
    const b = this.load();
    const summaries: DatasetDocumentSummary[] = b.documents.map(summary);
    return { generatedAt: b.generatedAt, stages: b.stages, documents: summaries };
  }

  // Our guidelines and the UMR 0.9 sections they cite (platform/tools/build_guidelines_bundle.py).
  guidelines(): Guidelines {
    if (!this.guidelinesBundle) {
      const path =
        process.env.GUIDELINES_BUNDLE ?? join(process.cwd(), "data", "guidelines-bundle.json");
      try {
        this.guidelinesBundle = JSON.parse(readFileSync(path, "utf8")) as Guidelines;
      } catch {
        throw new HttpException(
          { code: "GUIDELINES_UNAVAILABLE", message: "The guidelines bundle is not built yet" },
          503,
        );
      }
    }
    return this.guidelinesBundle;
  }

  document(id: string): DatasetDocument {
    const doc = this.load().documents.find((d) => d.id === id);
    if (doc) return { ...doc, origin: "reviewed" };
    // not a reviewed document: look among the model-output ones (ids are d + 4 digits)
    const file = join(this.dataDir(), "expansion", "docs", `${id}.json`);
    if (/^d\d{4}$/.test(id) && existsSync(file))
      return JSON.parse(readFileSync(file, "utf8")) as DatasetDocument;
    throw new HttpException({ code: "NOT_FOUND", message: "No such dataset document" }, 404);
  }
}

function summary(d: DatasetDocument): DatasetDocumentSummary {
  return {
    id: d.id,
    stage: d.stage,
    split: d.split,
    domain: d.domain,
    source: d.source,
    sentenceCount: d.sentences.length,
    hasDocLevel: d.docLevel !== null,
    origin: "reviewed",
  };
}
