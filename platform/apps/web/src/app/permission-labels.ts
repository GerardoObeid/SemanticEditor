import type { Permission } from "@semproj/contracts";

// How each permission is named in the interface.
export const PERMISSION_LABELS: Record<Permission, string> = {
  editor: "Editor",
  "editor.debug": "Debug mode",
  "users.manage": "People & access",
  developer: "Dataset construction",
  review: "Review comments",
  "review.admin": "Review administration",
};
