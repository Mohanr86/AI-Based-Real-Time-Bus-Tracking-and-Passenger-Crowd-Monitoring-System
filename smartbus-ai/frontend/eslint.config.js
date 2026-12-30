import react from "eslint-plugin-react";
export default [
  {
    files: ["src/**/*.jsx"],
    plugins: { react },
    languageOptions: { parserOptions: { ecmaFeatures: { jsx: true } } },
    rules: {
      "react/jsx-uses-vars": "error",
      "react/react-in-jsx-scope": "error",
      "no-unused-vars": "error",
      "react/jsx-no-undef": "error",
    },
  },
];
