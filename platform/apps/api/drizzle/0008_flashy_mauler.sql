CREATE TABLE "review_suspects" (
	"id" text PRIMARY KEY NOT NULL,
	"sentence_id" text NOT NULL,
	"doc_id" text NOT NULL,
	"dataset_version" text NOT NULL,
	"text" text NOT NULL,
	"graph_md5" text NOT NULL,
	"source" text NOT NULL,
	"kind" text NOT NULL,
	"severity" text,
	"what" text NOT NULL,
	"targets" jsonb DEFAULT '[]'::jsonb NOT NULL,
	"suggestions" jsonb DEFAULT '[]'::jsonb NOT NULL,
	"opinions" jsonb DEFAULT '[]'::jsonb NOT NULL,
	"proposals" jsonb DEFAULT '[]'::jsonb NOT NULL,
	"evidence" text,
	"held_because" text,
	"priority" integer DEFAULT 1 NOT NULL,
	"imported_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "suspect_decisions" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"suspect_id" text NOT NULL,
	"user_id" uuid NOT NULL,
	"graph_md5" text NOT NULL,
	"decision" text NOT NULL,
	"exported_batch" text,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
ALTER TABLE "review_comments" ADD COLUMN "suspect_id" text;--> statement-breakpoint
ALTER TABLE "suspect_decisions" ADD CONSTRAINT "suspect_decisions_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
CREATE INDEX "review_suspects_sentence_idx" ON "review_suspects" USING btree ("sentence_id");--> statement-breakpoint
CREATE INDEX "review_suspects_priority_idx" ON "review_suspects" USING btree ("priority");--> statement-breakpoint
CREATE UNIQUE INDEX "suspect_decisions_one_uq" ON "suspect_decisions" USING btree ("suspect_id","user_id","graph_md5");--> statement-breakpoint
CREATE INDEX "suspect_decisions_suspect_idx" ON "suspect_decisions" USING btree ("suspect_id");--> statement-breakpoint
CREATE INDEX "review_comments_suspect_idx" ON "review_comments" USING btree ("suspect_id");