import { BadRequestException, Injectable, PipeTransform } from "@nestjs/common";
import type { ZodTypeAny } from "zod";

// HTTP validation happens before use cases: the body is parsed by a runtime
// schema from packages/contracts and never reaches the service unvalidated.
@Injectable()
export class ZodValidationPipe<T extends ZodTypeAny> implements PipeTransform {
  constructor(private readonly schema: T) {}

  transform(value: unknown): T["_output"] {
    const result = this.schema.safeParse(value);
    if (!result.success) {
      const issues = result.error.issues
        .map((i) => `${i.path.join(".") || "body"}: ${i.message}`)
        .join("; ");
      throw new BadRequestException({ code: "VALIDATION_FAILED", message: issues });
    }
    return result.data;
  }
}
