// What the Home page says about the project: references, the timeline and the uses of UMR.
// Bibliographic data was checked by search against the ACL Anthology, the publishers and arXiv on
// 2026-12-15. Where only the first author was confirmed, the entry says "et al.". Each
// timeline line cites by number. Nothing here is a result of ours except the last timeline line.

export interface Reference {
  n: number;
  cite: string; // authors, year, title
  venue: string;
  url: string;
}

export const REFERENCES: Reference[] = [
  {
    n: 1,
    cite: "Palmer, M., Gildea, D., Kingsbury, P. (2005). The Proposition Bank: An Annotated Corpus of Semantic Roles.",
    venue: "Computational Linguistics 31(1), 71–106",
    url: "https://aclanthology.org/J05-1004/",
  },
  {
    n: 2,
    cite: "Banarescu, L., Bonial, C., Cai, S., et al. (2013). Abstract Meaning Representation for Sembanking.",
    venue: "Linguistic Annotation Workshop VII, 178–186",
    url: "https://aclanthology.org/W13-2322/",
  },
  {
    n: 3,
    cite: "Cai, S., Knight, K. (2013). Smatch: an Evaluation Metric for Semantic Feature Structures.",
    venue: "ACL 2013 (short papers), 748–752",
    url: "https://aclanthology.org/P13-2131/",
  },
  {
    n: 4,
    cite: "Abzianidze, L., Bjerva, J., Evang, K., et al. (2017). The Parallel Meaning Bank: Towards a Multilingual Corpus of Translations Annotated with Compositional Meaning Representations.",
    venue: "EACL 2017 (short papers), 242–247",
    url: "https://aclanthology.org/E17-2039/",
  },
  {
    n: 5,
    cite: "Oepen, S., et al. (2019). MRP 2019: Cross-Framework Meaning Representation Parsing.",
    venue: "CoNLL 2019 shared task, 1–27",
    url: "https://aclanthology.org/K19-2001/",
  },
  {
    n: 6,
    cite: "Van Gysel, J. E. L., et al. (2021). Designing a Uniform Meaning Representation for Natural Language Processing.",
    venue: "KI – Künstliche Intelligenz 35, 343–360",
    url: "https://doi.org/10.1007/s13218-021-00722-w",
  },
  {
    n: 7,
    cite: "Zhao, J., Xue, N., Van Gysel, J., Choi, J. D. (2021). UMR-Writer: A Web Application for Annotating Uniform Meaning Representations.",
    venue: "EMNLP 2021 (demonstrations), 160–167",
    url: "https://aclanthology.org/2021.emnlp-demo.19",
  },
  {
    n: 8,
    cite: "Bevilacqua, M., Blloshmi, R., Navigli, R. (2021). One SPRING to Rule Them Both: Symmetric AMR Semantic Parsing and Generation without a Complex Pipeline.",
    venue: "AAAI 2021, 12564–12573",
    url: "https://ojs.aaai.org/index.php/AAAI/article/view/17489",
  },
  {
    n: 9,
    cite: "Bai, X., Chen, Y., Zhang, Y. (2022). Graph Pre-training for AMR Parsing and Generation.",
    venue: "ACL 2022 (long papers), 6001–6015",
    url: "https://aclanthology.org/2022.acl-long.415",
  },
  {
    n: 10,
    cite: "Geng, S., et al. (2023). Grammar-Constrained Decoding for Structured NLP Tasks without Finetuning.",
    venue: "EMNLP 2023, 10932–10952",
    url: "https://aclanthology.org/2023.emnlp-main.674",
  },
  {
    n: 11,
    cite: "Yamaguchi, F., Golde, N., Arp, D., Rieck, K. (2014). Modeling and Discovering Vulnerabilities with Code Property Graphs.",
    venue: "IEEE Symposium on Security and Privacy 2014, 590–604",
    url: "https://mlsec.tu-berlin.de/docs/2014-ieeesp.pdf",
  },
  {
    n: 12,
    cite: "UMR Parsing Shared Task, first edition (2026). Task page of the organizers; the overview paper by Štěpánek et al. is in the proceedings of the DMR 2026 workshop, pp. 136–147.",
    venue: "DMR 2026, collocated with LREC",
    url: "https://ufal.mff.cuni.cz/umr-parsing",
  },
  {
    n: 13,
    cite: "SETUP: Sentence-level English-To-Uniform Meaning Representation Parser (2025).",
    venue: "arXiv:2512.07068",
    url: "https://arxiv.org/abs/2512.07068",
  },
];

export interface TimelineItem {
  year: string;
  title: string;
  text: string;
  refs: number[];
  ours?: boolean;
}

export const TIMELINE: TimelineItem[] = [
  {
    year: "2005",
    title: "PropBank",
    text: "Verbs get numbered roles (ARG0, ARG1…) in an annotated corpus. It is the inventory of concepts and roles our graphs use.",
    refs: [1],
  },
  {
    year: "2013",
    title: "Abstract Meaning Representation and Smatch",
    text: "Whole sentences become rooted graphs, and a metric to compare two graphs appears the same year.",
    refs: [2, 3],
  },
  {
    year: "2014",
    title: "Code property graphs",
    text: "In software security, a program is merged into one graph of syntax, control flow and dependencies. A parallel from another field, and the seed of the code direction below.",
    refs: [11],
  },
  {
    year: "2017",
    title: "Parallel Meaning Bank",
    text: "Meaning annotations in English are carried over to German, Italian and Dutch translations.",
    refs: [4],
  },
  {
    year: "2019",
    title: "MRP shared task",
    text: "Five meaning-representation frameworks parsed in one task, with eighteen teams taking part.",
    refs: [5],
  },
  {
    year: "2021",
    title: "Uniform Meaning Representation",
    text: "AMR is extended to many languages, including low-resource ones, and a document level is added for aspect, modality, time and coreference. The same year brings the UMR-Writer annotation tool and SPRING, a sequence-to-sequence AMR parser.",
    refs: [6, 7, 8],
  },
  {
    year: "2022",
    title: "Pre-training on graphs",
    text: "AMRBART trains a language model on AMR graphs themselves, not only on text.",
    refs: [9],
  },
  {
    year: "2023",
    title: "Grammar-constrained decoding",
    text: "A formal grammar limits what a language model may write while it decodes, with no extra training.",
    refs: [10],
  },
  {
    year: "2025",
    title: "SETUP",
    text: "A sentence-level English-to-UMR parser is described in December.",
    refs: [13],
  },
  {
    year: "2026",
    title: "First shared task on UMR parsing",
    text: "Held at the DMR workshop with LREC, on seven languages. Systems are scored with a matching method that uses the alignment between nodes and words.",
    refs: [12],
  },
  {
    year: "2026",
    title: "This project, at EURECOM",
    text: "A sentence parser (Qwen3-1.7B with a LoRA adapter), a rule-based aligner, a document-level model, a dataset of 919 documents of which 200 are reviewed, and this platform to browse, edit and review it.",
    refs: [],
    ours: true,
  },
];

export type UseStatus = "Built" | "Next" | "Idea";

export interface Use {
  status: UseStatus;
  title: string;
  text: string;
  refs: number[];
}

// Uses that exist or are planned, then extensions. "Idea" means nobody here has built or tested it.
export const USES: Use[] = [
  {
    status: "Built",
    title: "Building and reviewing UMR data",
    text: "Browse documents with their sentence graphs, word alignments and document-level links, flag what is wrong, and propose a fix. Nothing changes in the dataset until an administrator accepts it.",
    refs: [7],
  },
  {
    status: "Built",
    title: "Checking senses against PropBank",
    text: "Select a node and see the rolesets listed for its lemma, the ones nearest in meaning to the words it is aligned to, and the roles of each.",
    refs: [1],
  },
  {
    status: "Next",
    title: "Editing a text through its graph",
    text: "The assistant proposes a change to the graph, the platform shows what would change, and only then is the text rewritten. The question to answer first is whether this really limits drift compared with rewriting the text directly. We have not measured that yet.",
    refs: [],
  },
  {
    status: "Next",
    title: "Checking that a rewrite kept the meaning",
    text: "Parse the text before and after, compare the two graphs with an overlap score, and list the nodes that changed.",
    refs: [3],
  },
  {
    status: "Idea",
    title: "Following events through a document",
    text: "Time, modality and coreference links across sentences give a timeline of who did what, and how sure the author is. Our document-level labels are written by a model, so this stays a prototype.",
    refs: [6],
  },
  {
    status: "Idea",
    title: "Mapping code and infrastructure",
    text: "Treat a README, a runbook or a change request as a meaning graph, and link its nodes to the graphs of the system: code property graphs for programs, service and dependency graphs for infrastructure. A request such as “move the queue to another region” would become a visible edit on both graphs, which can be checked before it is applied.",
    refs: [11],
  },
  {
    status: "Idea",
    title: "Constrained generation from semantic knowledge",
    text: "Limit what a generator may write to graphs the knowledge allows: roles the PropBank roleset defines, relations our guidelines accept. Grammar-constrained decoding does this for syntax today; the extension is to constrain by meaning.",
    refs: [10, 1],
  },
  {
    status: "Idea",
    title: "Cross-lingual and low-resource work",
    text: "UMR was designed to carry the same meaning across languages with very different morphology, so one tool and one review process can serve languages that have little data.",
    refs: [6],
  },
];
