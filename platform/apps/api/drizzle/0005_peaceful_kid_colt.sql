CREATE TABLE "document_analyses" (
	"document_id" uuid PRIMARY KEY NOT NULL,
	"analyzed_at" timestamp with time zone DEFAULT now() NOT NULL,
	"annotation" jsonb NOT NULL,
	"problems" jsonb DEFAULT '[]'::jsonb NOT NULL,
	"left_out" jsonb DEFAULT '[]'::jsonb NOT NULL,
	"umr_text" text DEFAULT '' NOT NULL,
	"seconds" text DEFAULT '0' NOT NULL
);
--> statement-breakpoint
ALTER TABLE "sentence_graphs" ADD COLUMN "words" jsonb DEFAULT '[]'::jsonb NOT NULL;--> statement-breakpoint
ALTER TABLE "sentence_graphs" ADD COLUMN "alignment" jsonb DEFAULT '{}'::jsonb NOT NULL;--> statement-breakpoint
ALTER TABLE "document_analyses" ADD CONSTRAINT "document_analyses_document_id_documents_id_fk" FOREIGN KEY ("document_id") REFERENCES "public"."documents"("id") ON DELETE cascade ON UPDATE no action;