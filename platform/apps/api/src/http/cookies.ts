export const SESSION_COOKIE = "semproj_session";
export const OAUTH_TX_COOKIE = "semproj_oauth_tx";

export const SESSION_IDLE_MINUTES = 30;
export const SESSION_ABSOLUTE_HOURS = 8;
export const OAUTH_TX_MINUTES = 10;

export const sessionCookieOptions = (secure: boolean) =>
  ({
    httpOnly: true,
    sameSite: "lax",
    secure,
    path: "/",
  }) as const;
