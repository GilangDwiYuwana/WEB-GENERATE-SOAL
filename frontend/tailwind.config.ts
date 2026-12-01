import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          navy: "#103D34",
          "navy-dark": "#0B2E27",
          "navy-light": "#EAF0E0",
          green: "#24694F",
          "green-dark": "#19503B",
          "green-light": "#DDF0E5",
          ink: "#193C35",
        },
        studio: {
          bg: "#F4F6F1",
          surface: "#FFFFFF",
          sidebar: "#103D34",
          "sidebar-active": "#255247",
          lime: "#D7ED9C",
          "lime-bar": "#D5EE9B",
          terracotta: "#B7442A",
          "terracotta-dark": "#9B3823",
          banner: "#EAF0E0",
          border: "#E1E6DC",
          input: "#FBFCF8",
          "input-border": "#D8E1D2",
          muted: "#5D6F61",
        },
      },
      fontFamily: {
        sans: [
          "Inter",
          "-apple-system",
          "BlinkMacSystemFont",
          '"Segoe UI"',
          "system-ui",
          "sans-serif",
        ],
      },
    },
  },
  plugins: [],
};

export default config;
