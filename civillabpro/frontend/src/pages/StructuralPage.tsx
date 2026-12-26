import { DisciplinePage } from "./DisciplinePage";

// What joins the registry next (docs/ROADMAP.md): every member of phases 1 and 2 has an engine.
const NEXT = ["Water tanks to IS 3370 (rectangular, circular, ESR, GSR)", "Box and pipe culvert", "Ductile detailing to IS 13920 (with frame context)"];

export function StructuralPage() {
  return (
    <DisciplinePage
      title="Structural design"
      subtitle="Limit state design to IS 456:2000. Each design produces its calculation, bar bending schedule, quantities and drawing."
      discipline="structural"
      next={{ title: "Next members", intro: "These join the same workspace as they are built and hand-checked, one at a time.", items: NEXT }}
    />
  );
}
