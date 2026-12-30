export const THEME = {
  colors: {
    cream: "#F8F3E8",
    paper: "#F1E9DA",
    ink: "#1F242D",
    slate: "#2D3748",
    slateDark: "#161B24",
    terracotta: "#D15C3E",
    mustard: "#E5A831",
    teal: "#1E7A78",
    sage: "#5E7C5A",
    sky: "#6FA6B3",
    white: "#FFFDF8",
    muted: "#5E6572",
  },
  fonts: {
    display:
      "'Inter', 'Plus Jakarta Sans', 'SF Pro Display', 'Helvetica Neue', Arial, sans-serif",
    serif: "Georgia, 'Times New Roman', serif",
    mono: "'SF Mono', 'JetBrains Mono', Menlo, monospace",
  },
  shadow: {
    hard: "8px 8px 0px #1F242D",
    hardSm: "5px 5px 0px #1F242D",
    hardLg: "12px 12px 0px #1F242D",
  },
  border: {
    ink: "4px solid #1F242D",
    inkThin: "3px solid #1F242D",
    inkThick: "6px solid #1F242D",
  },
} as const;

export const SPRING_SNAPPY = {
  damping: 14,
  stiffness: 180,
  mass: 0.7,
};

export const SPRING_BOUNCY = {
  damping: 11,
  stiffness: 150,
  mass: 0.85,
};
