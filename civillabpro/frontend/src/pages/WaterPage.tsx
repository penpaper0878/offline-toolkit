import { DisciplinePage } from "./DisciplinePage";

// The water engineering items of the backlog, in the roadmap's order (phase 3).
const NEXT = ["Water demand, fire demand and peak factors", "Transmission main", "Reservoirs: ESR, GSR, sump and intake well",
  "Distribution network with HGL and EGL (solved through the job queue)", "EPANET import and export", "Pump selection", "Treatment plant units"];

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
