/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["../app/templates/**/*.html"],
  theme: {
    extend: {
      colors: {
        // Same ramp as the templates use -- 'gold' has no Tailwind default
        // to fall back to, so every shade referenced anywhere must be listed
        // here explicitly (see app/templates/README note in base.html history).
        emerald: {
          DEFAULT: "#0F5132", 50: "#EAF3EE", 100: "#CFE4D8", 200: "#A3CBB4",
          300: "#74AF8F", 400: "#4B9370", 500: "#2C7752", 600: "#0F5132",
          700: "#0B3D26", 800: "#082C1B", 900: "#051D12",
        },
        gold: {
          DEFAULT: "#C9A227", 50: "#FBF6E7", 100: "#F3E4B0", 200: "#EAD37D",
          300: "#E0C158", 400: "#D6B23E", 500: "#CBAE2C", 600: "#C9A227",
          700: "#A6841E", 800: "#7D6417", 900: "#5A4810",
        },
      },
      fontFamily: {
        sans: ["-apple-system", "BlinkMacSystemFont", '"Segoe UI"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
