// Dependency-direction rules only (structure is checked by review):
// - domain code must not import Nest, Drizzle or adapter code
// - packages/contracts must not import application code
// The web app must not import anything from apps/api (it talks over HTTP only).
export default [
  {
    files: ["packages/**/*.ts"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["@nestjs/*", "drizzle-orm", "pg", "apps/*"],
              message: "contracts stay dependency-free",
            },
          ],
        },
      ],
    },
  },
  {
    files: ["apps/api/src/**/domain/**/*.ts"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            { group: ["@nestjs/*", "drizzle-orm", "pg"], message: "domain stays framework-free" },
            {
              group: ["**/adapters/**", "**/http/**", "**/database/**"],
              message: "domain must not import adapters, HTTP or database code",
            },
          ],
        },
      ],
    },
  },
];
