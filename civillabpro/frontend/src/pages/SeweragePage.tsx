import { DisciplinePage } from "./DisciplinePage";

// The sewerage engineering items of the backlog, in the roadmap's order (phase 4).
const NEXT = [
  "Manholes: their sizes by depth, the drop connections, the schedule and the quantities",
  "Sewage pumping station: the wet well by the pumps' cycle, the pumps and the rising main",
  "Sewage treatment: screens, grit chambers, primary settling and the activated sludge process",
  "Sewage treatment by sequencing batch reactors, moving bed biofilm reactors and UASB reactors, and the sludge",
  "Reuse of the treated sewage",
  "Box and pipe culverts",
];

export function SeweragePage() {
  return (
    <DisciplinePage
      title="Sewerage engineering"
      subtitle="Sewerage schemes to the CPHEEO manual. Each calculation produces its sheet, charts and report, saved and revised like a design."
      discipline="sewerage"
      next={{ title: "Next calculations", intro: "These join the same workspace as they are built and hand-checked, one at a time.", items: NEXT }}
    />
  );
}
