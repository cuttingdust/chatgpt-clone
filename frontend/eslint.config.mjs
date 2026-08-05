import { defineConfig } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";

export default defineConfig([
  ...nextVitals,
  {
    rules: {
      "@next/next/no-html-link-for-pages": "off",
      // Data-loading effects intentionally update request state after mount.
      "react-hooks/set-state-in-effect": "off",
    },
  },
]);
