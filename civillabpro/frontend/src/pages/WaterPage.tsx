import { DisciplinePage } from "./DisciplinePage";

// The water engineering items of the backlog, in the roadmap's order (phase 3).
const NEXT = ["Pump selection: the duty point against the system curve, NPSH", "Treatment plant units", "Extended period simulation of a network, with its pumps and valves"];

export function WaterPage() {
  return (
    <DisciplinePage
      title="Water engineering"
      subtitle="Water supply schemes to the CPHEEO manual. Each calculation produces its sheet, charts and report, saved and revised like a design."
      discipline="water"
      next={{ title: "Next calculations", intro: "These join the same workspace as they are built and hand-checked, one at a time.", items: NEXT }}
    />
  );
}
