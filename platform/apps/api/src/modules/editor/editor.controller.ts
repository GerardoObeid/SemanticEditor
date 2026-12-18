import {
  Body,
  Controller,
  Delete,
  Get,
  HttpCode,
  Param,
  ParseUUIDPipe,
  Post,
  Put,
  UseGuards,
} from "@nestjs/common";
import {
  applyEditsSchema,
  type ApplyEditsInput,
  createDocumentSchema,
  createPromptSchema,
  parseDocumentSchema,
  updateDocumentSchema,
  type AnalyzeDocumentInput,
  analyzeDocumentSchema,
  type CreateDocumentInput,
  type PreviewEditInput,
  previewEditSchema,
  type CreatePromptInput,
  type ParseDocumentInput,
  type UpdateDocumentInput,
} from "@semproj/contracts";
import { AuthGuard } from "../../http/auth.guard";
import { CsrfGuard } from "../../http/csrf.guard";
import { PermissionGuard, RequirePermission } from "../../http/permission.guard";
import { ZodValidationPipe } from "../../http/zod-validation.pipe";
import { CurrentUser, type RequestUser } from "../../http/current-user.decorator";
import { EditorService } from "./editor.service";
import { EditsService } from "./edits.service";

// The editor is one capability behind one permission; debug reads need the
// debug permission. 404 for a document that is not yours (ownership is in the
// query), never a distinction between "not exists" and "not yours".
@Controller("api/editor")
@UseGuards(AuthGuard, PermissionGuard, CsrfGuard)
@RequirePermission("editor")
export class EditorController {
  constructor(
    private readonly editor: EditorService,
    private readonly edits: EditsService,
  ) {}

  @Get("documents")
  listDocuments(@CurrentUser() user: RequestUser) {
    return this.editor.listDocuments(user.id);
  }

  @Post("documents")
  @HttpCode(201)
  createDocument(
    @CurrentUser() user: RequestUser,
    @Body(new ZodValidationPipe(createDocumentSchema)) body: CreateDocumentInput,
  ) {
    return this.editor.createDocument(user.id, body);
  }

  @Get("documents/:id")
  getDocument(@CurrentUser() user: RequestUser, @Param("id", ParseUUIDPipe) id: string) {
    return this.editor.getDocument(id, user.id);
  }

  @Put("documents/:id")
  updateDocument(
    @CurrentUser() user: RequestUser,
    @Param("id", ParseUUIDPipe) id: string,
    @Body(new ZodValidationPipe(updateDocumentSchema)) body: UpdateDocumentInput,
  ) {
    return this.editor.updateDocument(id, user.id, body);
  }

  @Delete("documents/:id")
  @HttpCode(204)
  async deleteDocument(@CurrentUser() user: RequestUser, @Param("id", ParseUUIDPipe) id: string) {
    await this.editor.deleteDocument(id, user.id);
  }

  @Post("documents/:id/parse")
  parseDocument(
    @CurrentUser() user: RequestUser,
    @Param("id", ParseUUIDPipe) id: string,
    @Body(new ZodValidationPipe(parseDocumentSchema)) body: ParseDocumentInput,
  ) {
    return this.editor.parseDocument(id, user.id, body);
  }

  // Whole-document analysis from the model service. A prediction, never stored.
  @Post("documents/:id/analysis")
  analyzeDocument(
    @CurrentUser() user: RequestUser,
    @Param("id", ParseUUIDPipe) id: string,
    @Body(new ZodValidationPipe(analyzeDocumentSchema)) body: AnalyzeDocumentInput,
  ) {
    return this.editor.analyzeDocument(id, user.id, body.confirm === true);
  }

  // Read-only preview of a prompt: nothing is applied or stored.
  @Post("documents/:id/preview")
  previewEdit(
    @CurrentUser() user: RequestUser,
    @Param("id", ParseUUIDPipe) id: string,
    @Body(new ZodValidationPipe(previewEditSchema)) body: PreviewEditInput,
  ) {
    return this.editor.previewEdit(id, user.id, body);
  }

  @Get("documents/:id/traces/:runId")
  @RequirePermission("editor.debug")
  getTrace(
    @CurrentUser() user: RequestUser,
    @Param("id", ParseUUIDPipe) id: string,
    @Param("runId", ParseUUIDPipe) runId: string,
  ) {
    return this.editor.getTrace(id, runId, user.id);
  }

  @Get("documents/:id/runs")
  listRuns(@CurrentUser() user: RequestUser, @Param("id", ParseUUIDPipe) id: string) {
    return this.editor.listRuns(id, user.id);
  }

  @Get("documents/:id/prompts")
  listPrompts(@CurrentUser() user: RequestUser, @Param("id", ParseUUIDPipe) id: string) {
    return this.editor.listPrompts(id, user.id);
  }

  @Post("documents/:id/prompts")
  @HttpCode(201)
  createPrompt(
    @CurrentUser() user: RequestUser,
    @Param("id", ParseUUIDPipe) id: string,
    @Body(new ZodValidationPipe(createPromptSchema)) body: CreatePromptInput,
  ) {
    return this.editor.createPrompt(id, user.id, body.text);
  }

  // Applies only the changes the person accepted, and keeps the step in the document's history.
  @Post("documents/:id/edits")
  @HttpCode(201)
  applyEdits(
    @CurrentUser() user: RequestUser,
    @Param("id", ParseUUIDPipe) id: string,
    @Body(new ZodValidationPipe(applyEditsSchema)) body: ApplyEditsInput,
  ) {
    return this.edits.apply(id, user.id, body);
  }

  @Get("documents/:id/edits")
  editHistory(@CurrentUser() user: RequestUser, @Param("id", ParseUUIDPipe) id: string) {
    return this.edits.history(id, user.id);
  }

  // Back to the document as it was before this step; the steps after it are undone too.
  @Post("documents/:id/edits/:editId/undo")
  @HttpCode(200)
  undoEdit(
    @CurrentUser() user: RequestUser,
    @Param("id", ParseUUIDPipe) id: string,
    @Param("editId", ParseUUIDPipe) editId: string,
  ) {
    return this.edits.undo(id, user.id, editId);
  }
}
