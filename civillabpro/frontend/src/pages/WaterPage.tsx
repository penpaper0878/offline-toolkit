import { DisciplinePage } from "./DisciplinePage";

// The roadmap's water engineering (phase 3) is built; the backlog's later items extend it.
const NEXT = [
  "The treatment plant's other units: plain sedimentation, tube settlers, slow sand and pressure filters, the sludge and the chemical house",
  "A distribution network's losses by Darcy-Weisbach, with its minor losses",
  "A simulation's junctions and pipes taken from a saved distribution network, and EPANET's rule-based controls",
  "Water quality in a network: the water's age and the chlorine's decay",
];

export function WaterPage() {
  return (
    <DisciplinePage
      title="Water engineering"
      subtitle="Water supply schemes to the CPHEEO manual. Each calculation produces its sheet, charts and report, saved and revised like a design."
      discipline="water"
      next={{ title: "Later calculations", intro: "The roadmap's water supply calculations are all here; these extend them, as the backlog lists them.", items: NEXT }}
    />
  );
}
