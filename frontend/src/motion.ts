// Shared framer-motion variants — DESIGN.md's motion philosophy: staggered
// entry (cascade, not all-at-once) and spring-based hover, never bouncy.
import type { Variants, Transition } from "framer-motion";

export const listContainer: Variants = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.06 } },
};

export const listItem: Variants = {
  hidden: { opacity: 0, y: 12 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.4, ease: [0.455, 0.03, 0.515, 0.955] } },
};

export const springHover: Transition = { type: "spring", stiffness: 300, damping: 20 };
