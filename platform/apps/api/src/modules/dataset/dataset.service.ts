import { Injectable, HttpException } from "@nestjs/common";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type {
  DatasetCatalog,
  DatasetDocument,
  DatasetDocumentSummary,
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
    if (!doc)
      throw new HttpException({ code: "NOT_FOUND", message: "No such dataset document" }, 404);
    return doc;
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
  };
}
