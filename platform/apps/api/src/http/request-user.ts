export interface RequestUser {
  id: string;
  email: string;
  displayName: string;
  permissions: string[];
  csrfToken: string;
  sessionId: string;
}
