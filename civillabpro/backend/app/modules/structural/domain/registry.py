"""Registry of element designers: the platform's calculations that take inputs and return a calculation sheet.

Each element type registers its input model and its design function. The API,
the persistence layer, the exports and the web workspace are written against
this registry, so adding a column, slab or footing is a new domain module plus
one entry here: no new endpoints, tables or screens for the shared parts.

The registry is every discipline's (D93): a water engineering calculation such as the population forecast is an element too, its
engine in its own module's domain, and so is a sewerage calculation such as the sewer network. An element that is not a structural member takes no number of members or marks and has no
schedule or drawing; one may report quantities of its own for an estimate (``takeoff``, D104: a sewer network's manhole schedule). The imports of other modules' domains here are the one sanctioned exception to the rule that a domain reaches only the
kernel and itself.

An element may also read its inputs from a file of another program and write its design as one (D96): its imports and exports,
each a format with a reader or a writer, served by the same two endpoints for every element (the distribution network's EPANET
file, WAT-040).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.modules.sewerage.domain import manholes as sewer_manholes
from app.modules.sewerage.domain import network as sewer_network
from app.modules.sewerage.domain import pumping_station as sewage_pumping
from app.modules.sewerage.domain import sewage_treatment
from app.modules.structural.domain import (
    beam,
    circular_column,
    circular_tank,
    column,
    combined_footing,
    combined_pile_cap,
    continuous_beam,
    dog_legged_stair,
    footing,
    groups,
    open_well_stair,
    pile_cap,
    rectangular_tank,
    retaining_wall,
    slab,
    slab_panels,
    stair_across,
    staircase,
    strap_footing,
    trapezoidal_footing,
)
from app.modules.water.domain import demand, distribution, epanet, intake, population, pumps, reservoir, simulation, transmission, treatment

DISCIPLINES = ("structural", "water", "sewerage")


@dataclass(frozen=True)
class FileImport:
    """A file an element's inputs are read from (D96): read(text, file name) gives {"values": the inputs to merge into a design's,
    "summary": lines saying what was read, "notes": what was left out or taken otherwise}, and raises ValueError, its messages in its
    attribute ``messages`` where it has more than one, for a file it cannot take. Nothing is saved: the editor merges the values."""

    format: str
    title: str
    extensions: tuple[str, ...]
    read: Callable[[str, str], dict[str, Any]]


@dataclass(frozen=True)
class FileExport:
    """A file a design is written as (D96): write(the engine's input, the result, a title) gives the file's text."""

    format: str
    title: str
    suffix: str
    media_type: str
    write: Callable[[Any, dict[str, Any], str], str]


@dataclass(frozen=True)
class ElementSpec:
    type: str
    title: str
    description: str
    engine_version: str
    code_basis: tuple[str, ...]
    input_model: type[BaseModel]
    design: Callable[[Any], dict[str, Any]]
    limitations: tuple[str, ...] = ()
    discipline: str = "structural"
    member: bool = True  # a structural member: the number of members and their marks (STR-028), a schedule, quantities and a drawing
    takeoff: bool = False  # a calculation that reports quantities for an estimate, its own lines (D104); a member always does
    imports: tuple[FileImport, ...] = ()
    exports: tuple[FileExport, ...] = ()

    def importer(self, fmt: str) -> FileImport | None:
        return next((f for f in self.imports if f.format == fmt), None)

    def exporter(self, fmt: str) -> FileExport | None:
        return next((f for f in self.exports if f.format == fmt), None)

    def input_schema(self) -> dict[str, Any]:
        """The input model's JSON schema with the definitions of list items inlined, as the property grid and the report read it, and,
        for a member, the fields every member shares (the members a design is for, STR-028) after its mark."""
        schema = self.input_model.model_json_schema()
        defs = schema.pop("$defs", {})
        if self.member:
            own = schema.get("properties", {})
            at = list(own).index("mark") + 1 if "mark" in own else 0
            items = list(own.items())
            schema["properties"] = dict(items[:at] + list(groups.schema_properties().items()) + items[at:])

        def inline(node: Any) -> Any:
            if isinstance(node, dict):
                if "$ref" in node:
                    return inline({**defs[node["$ref"].rsplit("/", 1)[-1]], **{k: v for k, v in node.items() if k != "$ref"}})
                return {k: inline(v) for k, v in node.items()}
            if isinstance(node, list):
                return [inline(v) for v in node]
            return node

        return inline(schema)  # type: ignore[no-any-return]

    def defaults(self) -> dict[str, Any]:
        """Every input at its default, a member's shared fields included."""
        own = self.input_model().model_dump(mode="json")
        return {**own, **groups.GroupInput().model_dump(mode="json")} if self.member else own

    def run(self, inputs: dict[str, Any]) -> tuple[BaseModel, groups.GroupInput, dict[str, Any]]:
        """Validate the inputs (pydantic's ValidationError on the first part that fails, a member's group first) and design: the engine's
        input, the group (one, for an element that is not a member), and the result for the group."""
        if not self.member:
            model = self.input_model.model_validate(inputs)
            return model, groups.GroupInput(), self.design(model)
        own, shared = groups.split(inputs)
        group = groups.GroupInput.model_validate(shared)
        model = self.input_model.model_validate(own)
        return model, group, groups.apply(self.design(model), group)


ELEMENTS: dict[str, ElementSpec] = {
    beam.ELEMENT_TYPE: ElementSpec(
        type=beam.ELEMENT_TYPE,
        title="RCC beam",
        description="Rectangular, T or L beam, simply supported or cantilever: flexure, shear, torsion, deflection and detailing.",
        engine_version=beam.ENGINE_VERSION,
        code_basis=beam.CODE_BASIS,
        input_model=beam.BeamInput,
        design=beam.design_beam,
        limitations=(
            "T and L beams take the slab as the flange (Cl. 23.1.2); the slab's own reinforcement is designed with the slab.",
            "Uniformly distributed load, or factored forces from an external analysis; continuous beams are their own element.",
            "With forces entered there is no diagram: the bars run the full length and the stirrups are at one spacing.",
            "Deflection by the span/depth rule of Cl. 23.2.1, or calculated by Annex C (short-term, shrinkage, creep) with the crack width of "
            "Annex F, from the loads; temperature effects are not calculated.",
            "Ductile detailing to IS 13920 is not applied.",
        ),
    ),
    continuous_beam.ELEMENT_TYPE: ElementSpec(
        type=continuous_beam.ELEMENT_TYPE,
        title="RCC continuous beam",
        description="Beam over two or more spans: by the coefficients of Tables 12 and 13 (equal spans, uniform load), or by elastic "
                    "analysis with redistribution of moments (any spans, point loads). Span and support sections, shear, deflection, "
                    "curtailment, anchorage, schedule and drawing for the whole beam.",
        engine_version=continuous_beam.ENGINE_VERSION,
        code_basis=continuous_beam.CODE_BASIS,
        input_model=continuous_beam.ContinuousBeamInput,
        design=continuous_beam.design_continuous_beam,
        limitations=(
            "One section for the whole beam (a section per span is STR-048); the elastic method takes a width for each support. Supports are "
            "knife edges and the end supports are free to rotate.",
            "Coefficients: three or more spans of one clear span (the longest where they differ by up to 15 percent), uniform load, no "
            "redistribution (Cl. 22.5.1).",
            "Elastic analysis: two to twelve spans, uniform and point loads, redistribution up to 30 percent (Cl. 37.1.1); support moments "
            "at the centre lines of the supports, or at the faces where the construction is monolithic (Cl. 22.6.2).",
            "Cantilevers at the ends with the elastic method only; their top bars are not curtailed. Torsion and ductile detailing to "
            "IS 13920 are not covered.",
            "Deflection by the span/depth rule of Cl. 23.2.1, or calculated by Annex C for every span and cantilever (I_r, I_gr and M_r "
            "weighted between supports and middle by Table 25; short-term, shrinkage, creep) with the crack widths of Annex F over the spans "
            "and supports; temperature effects are not calculated.",
        ),
    ),
    column.ELEMENT_TYPE: ElementSpec(
        type=column.ELEMENT_TYPE,
        title="RCC column",
        description="Rectangular tied column under axial load and biaxial bending: slenderness, minimum eccentricity, additional moments, ties.",
        engine_version=column.ENGINE_VERSION,
        code_basis=column.CODE_BASIS,
        input_model=column.ColumnInput,
        design=column.design_column,
        limitations=(
            "Rectangular tied columns; circular columns, tied or helical, are the RCC circular column.",
            "Axial load and end moments come from an external analysis; load combinations are not generated.",
            "Effective length from Table 28 or an entered factor; the frame stability charts of Annex E are not used.",
            "Additional moments are applied about the slender axes only.",
            "One lift per design. Ductile detailing to IS 13920 is not applied.",
        ),
    ),
    circular_column.ELEMENT_TYPE: ElementSpec(
        type=circular_column.ELEMENT_TYPE,
        title="RCC circular column",
        description="Circular column with a helix or circular ties under axial load and bending about two axes: slenderness, minimum "
                    "eccentricity, additional moments, the resultant moment at the weaker orientation of the bars, the helix of Cl. 39.4.",
        engine_version=circular_column.ENGINE_VERSION,
        code_basis=circular_column.CODE_BASIS,
        input_model=circular_column.CircularColumnInput,
        design=circular_column.design_circular_column,
        limitations=(
            "Bars of one size equally spaced on one circle. The moments about x and y are combined into their resultant (interpretation 142).",
            "The 1.05 of Cl. 39.4 for a helix is applied to the axial formula of Cl. 39.3 only (interpretation 143).",
            "Axial load and end moments come from an external analysis; load combinations are not generated.",
            "Effective length from Table 28 or an entered factor; the frame stability charts of Annex E are not used.",
            "One lift per design. The helix or ties are not carried through the beam-column joint; ductile detailing to IS 13920 is not applied.",
        ),
    ),
    slab.ELEMENT_TYPE: ElementSpec(
        type=slab.ELEMENT_TYPE,
        title="RCC slab",
        description="Solid slab panel, one-way or two-way by its spans and edges: Annex D coefficients, flexure, shear, deflection, corner torsion steel.",
        engine_version=slab.ENGINE_VERSION,
        code_basis=slab.CODE_BASIS,
        input_model=slab.SlabInput,
        design=slab.design_slab,
        limitations=(
            "One rectangular panel under uniform load; supports are beams or walls on all four edges.",
            "Continuous one-way panels use Tables 12 and 13, which assume three or more nearly equal spans.",
            "Unequal support moments of adjacent two-way panels are not distributed here: design the floor as RCC slab panels (Cl. 24.4.1).",
            "One bar size for the panel; no flat slabs, ribbed slabs, openings or concentrated loads.",
            "Table 26 coefficients are transcribed, not compared with a printed copy of the code (see the code register).",
            "Deflection by the span/depth rule (Cl. 23.2.1, Cl. 24.1 note 2), or calculated by Annex C on a metre strip across the short span: "
            "a continuous one-way strip as the end span of three or the middle of five equal spans, a two-way panel by its short span's "
            "middle strip under the Table 26 or 27 moments; crack widths by Annex F. Temperature effects are not calculated.",
        ),
    ),
    slab_panels.ELEMENT_TYPE: ElementSpec(
        type=slab_panels.ELEMENT_TYPE,
        title="RCC slab panels",
        description="A floor of two-way panels on a grid of beams: Table 26 moments for each panel, the unequal support moments of adjacent "
                    "panels distributed by stiffness (Cl. 24.4.1) and the spans adjusted, top bars extended past the points of contraflexure, "
                    "every panel checked.",
        engine_version=slab_panels.ENGINE_VERSION,
        code_basis=slab_panels.CODE_BASIS,
        input_model=slab_panels.SlabPanelsInput,
        design=slab_panels.design_slab_panels,
        limitations=(
            "A rectangular grid of bays, beams of one width on every grid line, one thickness, the same uniform load on every panel.",
            "Every panel spans two ways (l_y/l_x not more than 2) with its corners held down (Table 26); one-way bays stop the design.",
            "The difference of support moments is distributed once at each edge, by 1/l (3/4 of it to a discontinuous far edge), with no "
            "carry-over (interpretation 153).",
            "One bar size for the floor; no openings, cantilevers, concentrated or patterned loads.",
            "Cl. 24.4.1 and Table 26 are as commonly published, not compared with a printed copy of the code (see the code register).",
            "A side entered as continuous takes each panel's own Table 26 support moment, not distributed (the slab beyond is designed "
            "separately); its top bars run 0.3 l each side of the beam and are scheduled with this floor (interpretation 233).",
            "Deflection by the span/depth rule, or calculated by Annex C on each panel's short-span middle strip under its moments after "
            "Cl. 24.4.1 at service load; crack widths by Annex F for every panel's bottom bars and the top bars over every edge. "
            "Temperature effects are not calculated.",
        ),
    ),
    footing.ELEMENT_TYPE: ElementSpec(
        type=footing.ELEMENT_TYPE,
        title="RCC isolated footing",
        description="Rectangular pad under one column, flat, sloped or stepped: size from the bearing pressure, depths from bending and shear at every "
                    "section, central band steel.",
        engine_version=footing.ENGINE_VERSION,
        code_basis=footing.CODE_BASIS,
        input_model=footing.FootingInput,
        design=footing.design_footing,
        limitations=(
            "A sloped top is four planes from a level top round the column to the edges; a stepped top is one upper step with equal offsets "
            "beyond the column faces. Across a slope, sections are checked at twentieths of its run (interpretations 148 to 152).",
            "Service loads and moments from the column, with an allowance for own weight; one load case.",
            "Rigid footing in full contact: the pressure varies linearly under the moments, or its largest value is taken over the whole footing "
            "where chosen.",
            "Safe bearing pressure from the soil investigation; settlement is not checked.",
            "Combined footings are their own element; strap and pile footings are in the backlog.",
        ),
    ),
    combined_footing.ELEMENT_TYPE: ElementSpec(
        type=combined_footing.ELEMENT_TYPE,
        title="RCC combined footing",
        description="Rectangular footing of uniform depth under two columns: plan centred on the loads (or from a property line), bending "
                    "and shear along and across, punching around each column, bands of steel under the columns.",
        engine_version=combined_footing.ENGINE_VERSION,
        code_basis=combined_footing.CODE_BASIS,
        input_model=combined_footing.CombinedFootingInput,
        design=combined_footing.design_combined_footing,
        limitations=(
            "Two rectangular columns on the footing's long axis; service loads, moments along and across, and horizontal shears at the column "
            "bases, one load case. Sliding and overturning are checked where the dead loads are entered.",
            "Rigid footing: the pressure varies linearly each way. Each band across balances its own column; torsion along the footing is not "
            "modelled. Settlement is not checked.",
            "Uniform depth and no shear reinforcement: the depth is chosen for shear. The width is the least the bearing pressure allows; enter "
            "a wider one for a shallower footing.",
            "Bars along run the full length uncurtailed. For a heavier column at a property line use the trapezoidal or the strap footing.",
        ),
    ),
    trapezoidal_footing.ELEMENT_TYPE: ElementSpec(
        type=trapezoidal_footing.ELEMENT_TYPE,
        title="RCC trapezoidal footing",
        description="Combined footing for a heavier column at a property line: a trapezoid whose centroid stands on the loads' resultant, bending "
                    "and shear along with the width of each section, bands across under the columns, punching within the sloping sides, fanned bars along.",
        engine_version=trapezoidal_footing.ENGINE_VERSION,
        code_basis=trapezoidal_footing.CODE_BASIS,
        input_model=trapezoidal_footing.TrapezoidalFootingInput,
        design=trapezoidal_footing.design_trapezoidal_footing,
        limitations=(
            "Two rectangular columns on the footing's long axis, column 1 at the property line; service loads and moments in the plane of the "
            "length, one load case. Moments across and horizontal shears are not covered: use the rectangular combined footing for them.",
            "Rigid footing: the pressure varies linearly along it and is uniform across it. Settlement is not checked.",
            "A trapezoid symmetric about the axis, of uniform depth, without shear reinforcement. The resultant must lie in the middle third of the "
            "length; nearer the property line, use the strap footing.",
            "The bars along fan from end to end, at the minimum steel of the widest section; where a steep taper crowds them at the narrow "
            "end the footing is widened up to 3 m, and beyond that the engine stops. The bars along run the full length uncurtailed.",
        ),
    ),
    strap_footing.ELEMENT_TYPE: ElementSpec(
        type=strap_footing.ELEMENT_TYPE,
        title="RCC strap footing",
        description="A column at a property line on an eccentric pad, tied by a rigid strap beam to an interior column on its own pad: reactions "
                    "by statics, the strap's bending and shear with stirrups, the exterior pad across the strap, the interior pad as an isolated footing.",
        engine_version=strap_footing.ENGINE_VERSION,
        code_basis=strap_footing.CODE_BASIS,
        input_model=strap_footing.StrapFootingInput,
        design=strap_footing.design_strap_footing,
        limitations=(
            "Two rectangular columns on the strap's line, axial service loads only, one load case.",
            "The strap is rigid and kept off the soil between the pads; its own weight is within the sizing allowance and left out of its design.",
            "Pad 1 is no wider than twice its length unless entered; pad 2 is an isolated footing with equal projections.",
            "The strap is a rectangular beam of one section with one layer of top bars; uniform depth pads, no shear reinforcement in them.",
        ),
    ),
    pile_cap.ELEMENT_TYPE: ElementSpec(
        type=pile_cap.ELEMENT_TYPE,
        title="RCC pile cap",
        description="Cap on 2 to 16 piles under one column, rectangular, or on three piles in a triangle with its corners cut: the fewest piles "
                    "that carry the load, the least depth, bending at the column faces and the truss's ties; on three piles, bands of bars over "
                    "each pair of piles and a mesh above them, the cap checked on sections every 30 degrees; top bars where piles in tension "
                    "bend the cap upward, and side-face bars in a cap deeper than 750 mm; one-way shear with the piles shared by Cl. 34.2.4.2, "
                    "punching round the column and the most loaded pile, and the column's and piles' bars anchored in the cap.",
        engine_version=pile_cap.ENGINE_VERSION,
        code_basis=pile_cap.CODE_BASIS,
        input_model=pile_cap.PileCapInput,
        design=pile_cap.design_pile_cap,
        limitations=(
            "One rectangular column at the centre of a cap of uniform depth; layouts of 2 or 3 piles in a row, 3 in a triangle, 2 x 2, "
            "five, 3 x 2, 3 x 3, 4 x 3 and 4 x 4 at one spacing. For two to four columns in a line use the pile cap for columns in a line.",
            "Three piles in a triangle (interpretation 206): an equilateral triangle with P3 on the column's B axis, one orientation; "
            "the three bands alike and sized for the worst of them; bending and shear on sections every 30 degrees, a band counted at "
            "the cosine of its angle to the section; no top bars, so a pile in tension is refused.",
            "Rigid cap: each pile takes P/n and its share of the moments. Service axial load and moments, one load case; lateral loads, "
            "negative skin friction and the group's settlement are not covered.",
            "Bars uniform across the cap: the bottom bars bent up at the ends; top bars only where piles in tension bend the cap upward, "
            "bent down at the ends; side-face bars in a cap deeper than 750 mm from a web taken as at most 500 mm thick (interpretation 192).",
            "The safe load on a pile is entered from its design or load test; the piles themselves are not designed.",
            "IS 2911 (Part 1/Sec 2) is cited as commonly published, not compared with a printed copy (see the code register).",
        ),
    ),
    combined_pile_cap.ELEMENT_TYPE: ElementSpec(
        type=combined_pile_cap.ELEMENT_TYPE,
        title="RCC pile cap for columns in a line",
        description="Cap on 2 to 24 piles in rows under two, three or four columns in a line: the piles' group on the loads' resultant, the "
                    "fewest piles that carry the "
                    "loads with a cap that passes and the least concrete among them; the cap along as a beam on the lines of piles with the "
                    "greatest sagging and hogging at a column's face or a line of piles, bottom and top bars; bands across under each column to "
                    "the rows of piles; one-way shear with the piles shared by Cl. 34.2.4.2 and the other columns in the free body; punching "
                    "round each column, or neighbouring columns together where their perimeters meet, less the piles within; punching round "
                    "the most loaded pile; "
                    "bearing under the columns, the bars anchored, and side-face bars in a cap deeper than 750 mm.",
        engine_version=combined_pile_cap.ENGINE_VERSION,
        code_basis=combined_pile_cap.CODE_BASIS,
        input_model=combined_pile_cap.CombinedPileCapInput,
        design=combined_pile_cap.design_combined_pile_cap,
        limitations=(
            "Two, three or four rectangular columns on the cap's long axis; service loads and moments along and across, one load case. "
            "Lateral loads, negative skin friction and the group's settlement are not covered. Columns off the axis, or more than four, are "
            "not covered.",
            "Piles in 1 to 3 rows of 2 to 8 at one spacing, the group set out on the loads' resultant to the nearest 25 mm and the cap "
            "symmetric about it (interpretation 236); the fewest piles tries rows of up to 6, or up to 8 under a long line of columns "
            "(interpretation 240). One group under the whole line: separate groups under each column are not designed. The fewest piles "
            "govern; enter a layout to compare a wider, shallower cap.",
            "Rigid cap: each pile takes the plane's share of the loads and moments. Along, a beam on the lines of piles; across, a band "
            "under each column carries its load to the rows as a rigid cross beam (interpretation 237). Deep-beam action (Cl. 29) and "
            "strut-and-tie models are not used, so a short, deep cap is designed as a beam.",
            "Uniform depth and no shear reinforcement: the depth is chosen for shear. Bars along run the full length, bent up (top bars "
            "down) at the ends; no top bars across, so a row of piles in tension under a column is refused.",
            "The safe load on a pile is entered from its design or load test; the piles themselves are not designed.",
            "IS 2911 (Part 1/Sec 2) is cited as commonly published, not compared with a printed copy (see the code register).",
        ),
    ),
    retaining_wall.ELEMENT_TYPE: ElementSpec(
        type=retaining_wall.ELEMENT_TYPE,
        title="RCC retaining wall",
        description="Cantilever or counterfort wall of a stem on a base with a toe and a heel, retaining earth with a level or sloping backfill and a "
                    "surcharge, of one soil or layers parallel to its surface, cohesive or not, drained or with a water table behind it, and in "
                    "the earthquake: Rankine's pressure (Bell's with cohesion, Mazindrani and Ganjali's under a slope), the water's and the uplift, "
                    "Mononobe and Okabe's pressure and the wall's inertia (IS 1893 (Part 3)), below a water table on the submerged soil, overturning and sliding by Cl. 20 (with friction "
                    "alone, the passive pressure in front of the "
                    "base, or a shear key below the stem), the pressure under the base, the stem with every other bar stopped, the heel, the toe "
                    "and the key, and the bars developed; with counterforts, the stem and the heel as slabs spanning between them and each "
                    "counterfort a T-beam with its ties; the least base, stem and key that pass, or a thinner, wider base where it costs less "
                    "with the steel weighed against the concrete at a ratio of rates entered, per metre run.",
        engine_version=retaining_wall.ENGINE_VERSION,
        code_basis=retaining_wall.CODE_BASIS,
        input_model=retaining_wall.RetainingWallInput,
        design=retaining_wall.design_retaining_wall,
        limitations=(
            "A cantilever wall, the earth face of the stem vertical and its front face battered, or a counterfort wall; buttresses (on the "
            "front face) are not covered.",
            "Counterforts at even centres in each panel, its ends s/sqrt 6 beyond the end ones; the stem of uniform thickness in three bands "
            "of its height and the heel as slabs continuous over them by the coefficients of Table 12 and Table 13, the stem's bottom half a "
            "spacing a cantilever from the base, each counterfort a T-beam cantilevered from the base with its bars in one layer, tied to "
            "the stem and the heel (interpretations 207 to 210). In the earthquake the stem's bands and bottom take the soil's increment "
            "uniform over the height with the stem's inertia as dead load and the surcharge's a triangle as imposed, the counterforts the "
            "stem's moment on a spacing with their own inertia, and the heel every case; the base sized again with thicker counterforts "
            "where they are needed (interpretation 239).",
            "Rankine's active pressure, drained or with a level water table: below it the soil's effective pressure and the water's full "
            "pressure, the water in front not above the ground there, and the uplift linear between the heads at the heel's and the toe's "
            "ends (interpretations 199, 200). No flow through the soil.",
            "A layered or cohesive soil: up to three layers parallel to the backfill's surface, each with its own pressure, Bell's with "
            "cohesion (Mazindrani and Ganjali's under a slope), nought above the tension crack and not less than an equivalent fluid's 5 "
            "kN/m3 in a cohesive layer; the deepest layer the soil in front and under the base, its cohesion left out of the passive pressure "
            "and the least depth (interpretations 204, 212). In the earthquake, each layer on its own Mononobe and Okabe coefficients; with "
            "cohesion the static pressure raised by (C_a - K_a)(sigma'_v + q), the cohesion's share unchanged, and the least pressure in the "
            "ratio C_a / K_a (interpretation 241).",
            "The earthquake, as chosen, by the pseudo-static method: Mononobe and Okabe's pressure on the heel's plane, "
            "its increments at H_v/2 and 2 H_v/3, the inertia of the wall, any counterforts and the soil over the heel, both senses of the vertical "
            "coefficient, at the factors of Cl. 20 and within the middle third (interpretations 201 to 203). The seismic coefficients are "
            "entered from IS 1893 for the site.",
            "With a water table in the earthquake, the submerged soil's water moves with it: below the water table, Mononobe and Okabe's "
            "pressure on the buoyant weight at the steeper inclination atan(gamma_sat / gamma' alpha_h / (1 +/- alpha_v)), the soil's "
            "inertia on its saturated weight, and the water's pressure and the uplift hydrostatic; no hydrodynamic pressure of free water "
            "and no flow, a soil that would liquefy is not covered (interpretation 211).",
            "The passive pressure in front is Rankine's for level ground, on the base's front face or on a shear key below the stem, and "
            "counts only where the soil in front stays; it is left out of overturning and of the pressure under the base, and the key is not "
            "deeper than 600 mm unless entered (interpretations 193, 194).",
            "One surcharge, uniform over the backfill; line and strip loads near the wall are not covered.",
            "Per metre run of a straight wall; the ends of a panel, the contraction joints and the crack widths of Cl. 35.3.2 are not designed.",
        ),
    ),
    staircase.ELEMENT_TYPE: ElementSpec(
        type=staircase.ELEMENT_TYPE,
        title="RCC staircase",
        description="One flight of a waist-slab stair spanning along its length: on beams at its risers, on landings spanning across it "
                    "(each designed as a slab carrying the flight's reaction), or with its landings as one slab (Cl. 33.1), sides built "
                    "into walls and open wells (Cl. 33.2); bending, shear and deflection, the bars crossing below the top landing, and the "
                    "least waist that passes.",
        engine_version=staircase.ENGINE_VERSION,
        code_basis=staircase.CODE_BASIS,
        input_model=staircase.StaircaseInput,
        design=staircase.design_staircase,
        limitations=(
            "One straight flight spanning along its length, simply supported; stairs spanning across between stringer beams or walls, "
            "cantilevered treads, folded-plate and helical stairs are not covered.",
            "A landing spanning across the flight (Cl. 33.1(b)) is as wide as the flight, simply supported on walls or beams at its sides; "
            "a landing across a wider stair hall is not covered.",
            "The steps are unreinforced and the landings as thick as the waist; the flight's load is uniform over the going.",
            "Uniform imposed load on plan; a concentrated load on a tread, vibration and earthquake forces are not covered.",
        ),
    ),
    dog_legged_stair.ELEMENT_TYPE: ElementSpec(
        type=dog_legged_stair.ELEMENT_TYPE,
        title="RCC dog-legged stair",
        description="A whole dog-legged stair from floor to floor: the risers from the height, two flights side by side each spanning with "
                    "its part of the mid landing (Cl. 33.1(c)), the landing over the well shared between them, one waist for the stair, "
                    "and the landing reinforced across its whole breadth.",
        engine_version=dog_legged_stair.ENGINE_VERSION,
        code_basis=dog_legged_stair.CODE_BASIS,
        input_model=dog_legged_stair.DogLeggedStairInput,
        design=dog_legged_stair.design_dog_legged_stair,
        limitations=(
            "Two straight flights of one width, the second returning beside the first, on beams at the floors and one wall or beam across "
            "the landing's end; the supports of one width. Open-well stairs and landings spanning across the flights are not covered.",
            "Each flight is simply supported with its part of the landing, and carries half the landing over the well; the well's strip is "
            "checked as a slab spanning across between the flights.",
            "The steps are unreinforced and the landing as thick as the waist; headroom under the landing and the flights is not checked.",
            "Uniform imposed load on plan; a concentrated load on a tread, vibration and earthquake forces are not covered.",
        ),
    ),
    open_well_stair.ELEMENT_TYPE: ElementSpec(
        type=open_well_stair.ELEMENT_TYPE,
        title="RCC quarter-turn or open-well stair",
        description="A whole stair from floor to floor turning at quarter landings: two flights at right angles (quarter-turn), or three or "
                    "four round a well; each quarter landing common to two flights at right angles and carrying half its load each way "
                    "(Cl. 33.2), each flight spanning with its landings (Cl. 33.1(c)), one waist for the stair, and the flights' bars "
                    "crossing in the landings checked.",
        engine_version=open_well_stair.ENGINE_VERSION,
        code_basis=open_well_stair.CODE_BASIS,
        input_model=open_well_stair.OpenWellStairInput,
        design=open_well_stair.design_open_well_stair,
        limitations=(
            "Two, three or four straight flights of one width, each turning a right angle at a square quarter landing, on beams at the "
            "floors and walls or beams round the stair hall beyond the landings; the supports of one width. Of four flights the fourth comes "
            "down the hall over the floor at the first's foot, its going at most the well's and a landing's. Winders, half-space landings "
            "and flights of different widths are not covered.",
            "Each flight is simply supported with its landings, each landing at half its load (Cl. 33.2); the landings' two-way action and "
            "the corners' torsion are not counted.",
            "The steps are unreinforced and the landings as thick as the waist; headroom under the landings and the flights is not checked.",
            "Uniform imposed load on plan; a concentrated load on a tread, vibration and earthquake forces are not covered.",
        ),
    ),
    stair_across.ELEMENT_TYPE: ElementSpec(
        type=stair_across.ELEMENT_TYPE,
        title="RCC stair spanning across",
        description="A flight whose steps each span across it: between walls or stringer beams at both sides, or cantilevered from a wall "
                    "or beam at one side; each step with its share of the waist designed as a slab across the flight, the bars a step, the "
                    "distribution bars along it and the reactions on the supports.",
        engine_version=stair_across.ENGINE_VERSION,
        code_basis=stair_across.CODE_BASIS,
        input_model=stair_across.StairAcrossInput,
        design=stair_across.design_stair_across,
        limitations=(
            "One straight flight of equal steps; the walls, stringer beams or the wall or beam the steps cantilever from are designed apart, "
            "for the reactions, or the shear and moment, given here (a masonry wall must hold cantilevered steps down by its own weight).",
            "The load on a step perpendicular to the flight is taken by bending across it; the part along the slope is left to the flight in "
            "its own plane. Between walls the waist alone is designed, the steps' triangles carried as load; for a cantilever the step's "
            "mean depth is taken, the bars' centroid mid-tread (interpretation 196).",
            "Uniform imposed load on plan; a concentrated load at a cantilever's free end, vibration and earthquake forces are not covered.",
        ),
    ),
    rectangular_tank.ELEMENT_TYPE: ElementSpec(
        type=rectangular_tank.ELEMENT_TYPE,
        title="RCC rectangular water tank",
        description="A ground service reservoir or sump resting on the ground, of one to four compartments side by side, to IS 3370: the "
                    "walls analysed together as plates joined at the corners and the dividing walls, fixed or hinged at the floor and "
                    "their tops free or held by the roof; each compartment full or empty and the earth outside with the groundwater; each "
                    "face's bars for the moment with the direct tension from the meeting walls, the widths of the cracks, the stress in "
                    "the bars, the least steel of the surface zones and shear; the floor's mesh and the extra bars at the walls' feet; "
                    "flotation and the pressure on the ground. The plan and levels may be taken from a service reservoir saved in the "
                    "project.",
        engine_version=rectangular_tank.ENGINE_VERSION,
        code_basis=rectangular_tank.CODE_BASIS,
        input_model=rectangular_tank.RectangularTankInput,
        design=rectangular_tank.design_rectangular_tank,
        limitations=(
            "Rectangular, resting on the ground, the compartments side by side across their widths; a circular tank is designed with its "
            "own element; an elevated tank and its staging, and the earthquake's hydrodynamic pressures (IS 1893 (Part 2)) are not "
            "covered.",
            "The walls of uniform thickness, as plates of elastic, uncracked concrete (Poisson's ratio 0.2) on the theory of IS 3370 "
            "(Part 4)'s tables, solved together by finite elements in place of the tables' single panels; the floor holds a fixed base "
            "rigidly, and a roof tied to the walls holds their tops in their planes without restraining their turning (interpretation "
            "296).",
            "The limit state method throughout: the liquid and the earth at 1.5 at collapse, the widths of the cracks in service by IS 456 "
            "Annex F with the creep's long-term modulus, the stress in the bars within 0.8 f_y; the working-stress alternative is not "
            "offered (interpretations 297, 298).",
            "Each face's bars uniform over a group of walls (the side, the end, the dividing walls), the greatest of the group governing; "
            "extra bars at the corners over a lighter field are not worked (interpretation 302).",
            "The floor on the ground: the least steel both faces, the walls' thrust as direct tension, the walls' base moments at its "
            "edges spread by a beam on an elastic foundation (the modulus of subgrade reaction entered); under uplift its own weight "
            "against it, a floor spanning between the walls as a raft is not designed (interpretation 303).",
            "The roof slab, its beams and columns are designed with their own elements; here the roof's weight is on the floor and the "
            "ground, and a tied roof's force along the walls' tops is given for its design.",
            "Temperature and shrinkage beyond the least steel, the construction and movement joints, and the testing for watertightness "
            "are the site's (IS 3370 (Part 1)).",
        ),
    ),
    circular_tank.ELEMENT_TYPE: ElementSpec(
        type=circular_tank.ELEMENT_TYPE,
        title="RCC circular water tank",
        description="A ground service reservoir or sump of a circular plan resting on the ground, to IS 3370: the wall a cylindrical "
                    "shell fixed, hinged or free to slide at the floor, its top free or held by the roof, solved exactly; full, and empty "
                    "with the earth outside and the groundwater; the hoop bars in bands for the ring tension, the vertical bars for the "
                    "moment with extra bars at the foot, the widths of the cracks, the stress in the bars, the least steel and the shear; "
                    "a domed roof and its ring beam; the floor's mesh for the wall's thrust and its edge; flotation and the pressure on "
                    "the ground. The diameter and levels may be taken from a circular service reservoir saved in the project, each "
                    "compartment a tank.",
        engine_version=circular_tank.ENGINE_VERSION,
        code_basis=circular_tank.CODE_BASIS,
        input_model=circular_tank.CircularTankInput,
        design=circular_tank.design_circular_tank,
        limitations=(
            "Circular, resting on the ground, one tank of a uniform wall; a reservoir of two or more compartments is as many tanks alike "
            "(its members). Tanks in a ring or with a central column, an elevated tank and its staging (an Intze tank), a conical or "
            "tapered wall, and the earthquake's hydrodynamic pressures (IS 1893 (Part 2)) are not covered.",
            "The wall a thin cylindrical shell of elastic, uncracked concrete (Poisson's ratio 0.2) under axisymmetric pressures, solved "
            "exactly on the theory of IS 3370 (Part 4)'s tables in place of them, the pressures on its mid-surface; the floor holds a "
            "fixed or hinged foot rigidly, and a roof tied to the wall holds its top from moving without restraining its turning "
            "(interpretation 306).",
            "The limit state method throughout: the liquid and the earth at 1.5 at collapse, the widths of the cracks in service by IS 456 "
            "Annex F and IS 3370 (Part 2)'s direct tension with the creep's long-term modulus, the stress in the bars within 0.8 f_y; the "
            "working-stress alternative is not offered (interpretations 297, 298).",
            "The hoop bars alike on both faces and over each band's height, for its greatest ring tension; the vertical bars uniform round "
            "the wall, extra bars at the foot where its moment needs them (interpretation 307).",
            "The dome by the membrane theory: its compression, its buckling against a quarter of the classical pressure with the long-term "
            "modulus, and the least steel; the bending near its foot is not worked. The ring beam takes the dome's thrust alone, as a "
            "tie, the wall's top free beneath it (interpretations 308, 309).",
            "The floor on the ground: the least steel both faces, raised where the wall's thrust needs more, and the wall's base moment at "
            "its edge spread by a beam on an elastic foundation (the modulus of subgrade reaction entered); under uplift its own weight "
            "against it, a floor spanning as a raft is not designed (interpretations 303, 310).",
            "A roof slab, its beams and columns are designed with their own elements; here the roof's weight is on the floor and the "
            "ground, and a tied roof's pull at the wall's top is given for its design. The joints of a hinged or sliding foot are not "
            "designed.",
            "Temperature and shrinkage beyond the least steel, the construction and movement joints, and the testing for watertightness "
            "are the site's (IS 3370 (Part 1)).",
        ),
    ),
    population.ELEMENT_TYPE: ElementSpec(
        type=population.ELEMENT_TYPE,
        title="Population forecast",
        description="A town's population at the base year, the intermediate stage and the end of the design period from its census "
                    "figures: five methods of the CPHEEO manual side by side, the design period checked against Table 2.1, one method or "
                    "their mean adopted.",
        engine_version=population.ENGINE_VERSION,
        code_basis=population.CODE_BASIS,
        input_model=population.PopulationInput,
        design=population.design_population_forecast,
        limitations=(
            "Census figures at equal intervals, oldest first, at least three. The methods project from the last census; a part interval "
            "is taken as a fraction of one (interpretation 247).",
            "Arithmetical, incremental and geometrical increase, decreasing rate of growth and the logistic curve, by formula. The simple "
            "and comparative graphical methods and the master plan method are not worked: compare their figures with these.",
            "The resident population only: a floating population (pilgrims, tourists, commuters) and institutions are added where the "
            "demand is worked out.",
            "The manual's 1999 edition; its clause numbers and Table 2.1 are as commonly published, not compared with a printed copy "
            "(see the code register).",
        ),
        discipline="water",
        member=False,
    ),
    demand.ELEMENT_TYPE: ElementSpec(
        type=demand.ELEMENT_TYPE,
        title="Water demand",
        description="The daily demand of a scheme at each stage of its design period: the per capita supply of the CPHEEO manual for the "
                    "kind of town, the floating population, institutions and bulk consumers, losses; the fire demand beside it; the peak "
                    "flow of the distribution system. The populations may be taken from a population forecast saved in the project.",
        engine_version=demand.ENGINE_VERSION,
        code_basis=demand.CODE_BASIS,
        input_model=demand.DemandInput,
        design=demand.design_water_demand,
        limitations=(
            "Table 2.2's per capita supply for the kind of town, or a larger figure; institutions at Table 2.3's rates, and industries and "
            "other bulk consumers entered, the same at every stage (interpretation 254).",
            "Losses added on the net demand (interpretation 253). The fire demand is given beside the average daily demand, for the "
            "reservoirs and the distribution's fire flow, not added to the daily figure (interpretation 255).",
            "One peak factor for the population served, or the factor of the hours of an intermittent supply where larger "
            "(interpretation 256); the transmission main's and the treatment works' design flows follow from the average daily demand "
            "with their hours of working.",
            "The manual's 1999 edition; its clause and table numbers are as commonly published, not compared with a printed copy "
            "(see the code register).",
        ),
        discipline="water",
        member=False,
    ),
    transmission.ELEMENT_TYPE: ElementSpec(
        type=transmission.ELEMENT_TYPE,
        title="Transmission main",
        description="A pumped or gravity main from the source to a reservoir: the design flow from the demand, the friction loss by "
                    "Hazen-Williams or Darcy-Weisbach, the diameters offered compared (by present worth when pumped, by the head available "
                    "by gravity), the hydraulic gradient along the route, the velocities, the pressures and the surge of a pump trip or "
                    "a valve's closure. The demand may be taken from a water demand saved in the project.",
        engine_version=transmission.ENGINE_VERSION,
        code_basis=transmission.CODE_BASIS,
        input_model=transmission.MainInput,
        design=transmission.design_transmission_main,
        limitations=(
            "One pipe of one diameter and material from the start to the delivery, flowing full; a branch, a booster or a change of "
            "diameter along the route is a main of its own.",
            "The diameter adopted from those offered, at the rates entered (illustrative in the worked example); the energy of every year "
            "of the period at that year's flow, the plant on the design flow (interpretation 263).",
            "The surge of an instantaneous stop by Joukowsky, of a slower one by Michaud, all along the main; surge protection is taken "
            "at the figure entered, to be confirmed by a surge analysis (interpretation 262). Air valves, scour valves and anchor blocks "
            "are not designed.",
            "The manual's values for transmission (the Hazen-Williams C, the velocity limits) are cited to the manual as a whole, its "
            "clause numbers not confirmed (see the code register).",
        ),
        discipline="water",
        member=False,
    ),
    reservoir.ELEMENT_TYPE: ElementSpec(
        type=reservoir.ELEMENT_TYPE,
        title="Service reservoir",
        description="The capacity and levels of a ground or elevated service reservoir, or of a clear water sump: the day's demand at the "
                    "design year, the balancing storage by the mass curve of the inflow and the outflow (or as hours of the day's "
                    "demand), the fire and breakdown reserves, the compartments sized and checked, and the lowest water level against the "
                    "critical point of the zone, with an elevated reservoir's staging. The demand may be taken from a water demand saved "
                    "in the project.",
        engine_version=reservoir.ENGINE_VERSION,
        code_basis=reservoir.CODE_BASIS,
        input_model=reservoir.ReservoirInput,
        design=reservoir.design_service_reservoir,
        limitations=(
            "The capacity and levels only: the structure (the walls, floor, roof and an elevated reservoir's staging, to IS 3370) is the "
            "water tank's design (STR-024), and the inlet, outlet, overflow and scour pipes are not sized.",
            "One day's flows: the inflow at a steady rate in its hours, the outflow by the demand through the day entered (illustrative in "
            "the worked example) or the hours of pumping out; the day's demand of the design year, the average day unless a maximum "
            "day factor is entered (interpretations 264, 265).",
            "The lowest water level checked against one critical point with the losses to it entered; the network's analysis (WAT-030) "
            "gives them (interpretation 269).",
            "The manual's values for storage (the residual heads, the share of the fire provision) are cited to the manual as a whole, its "
            "clause numbers not confirmed (see the code register).",
        ),
        discipline="water",
        member=False,
    ),
    intake.ELEMENT_TYPE: ElementSpec(
        type=intake.ELEMENT_TYPE,
        title="Intake well",
        description="The jack well at a river or reservoir from which the raw water pumps draw: the design flow for the demand with the "
                    "water used in treatment, the ports in tiers between the lowest water level and the highest flood level, their bar "
                    "screens sized for the entrance velocity, the well's diameter for the detention, the pumps and the ports, and the floor "
                    "and deck levels. The demand may be taken from a water demand saved in the project.",
        engine_version=intake.ENGINE_VERSION,
        code_basis=intake.CODE_BASIS,
        input_model=intake.IntakeInput,
        design=intake.design_intake_well,
        limitations=(
            "The hydraulic sizes and levels only: the well's structure and its foundation below the deepest scour, the approach bridge "
            "and the pump house are the structure's design, and the pumps' suction and duty are the pump selection's (WAT-050).",
            "Coarse bar screens on the ports; fine screens or strainers on the pumps' suction, a gravity conduit from a well in the river "
            "to a jack well on the bank, and the velocity in the well are not designed (interpretations 271 to 273).",
            "The river's levels are entered (the bed, the lowest water level and the highest flood level): the hydrology that gives them "
            "is not worked (interpretation 274).",
            "The values commonly taken for intakes (the entrance velocity, the detention, the depths over and under the ports) are inputs, "
            "and the manual is cited as a whole, its clause numbers not confirmed (see the code register).",
        ),
        discipline="water",
        member=False,
    ),
    distribution.ELEMENT_TYPE: ElementSpec(
        type=distribution.ELEMENT_TYPE,
        title="Distribution network",
        description="A looped or branched network of pipes fed by service reservoirs, solved at the peak of the design year by the "
                    "gradient method: each junction's draw from its population or as entered, the heads and the residual heads at the "
                    "junctions, the flow, velocity and loss in each pipe, and the hydraulic gradient and energy line along the route to "
                    "the critical junction, checked against the residual head for the storeys served, the least size of a pipe and the "
                    "velocity; read from an EPANET file and written as one.",
        engine_version=distribution.ENGINE_VERSION,
        code_basis=distribution.CODE_BASIS,
        input_model=distribution.NetworkInput,
        design=distribution.design_distribution_network,
        limitations=(
            f"Up to {distribution.MOST_SOURCES} reservoirs, {distribution.MOST_JUNCTIONS:,} junctions and {distribution.MOST_PIPES:,} pipes, "
            "solved in the request; a network of many long loops, whose equations would take too long to solve, is refused, to be "
            "designed by zones (D96). A network is entered in the tables or imported from an EPANET file, and exported as one (WAT-040).",
            "One steady state, the peak of the design year with each reservoir at its lowest water level: the day's variation (an "
            "extended period), pumps, valves and a fire flow at a hydrant are not modelled; pumps are the pump selection's (WAT-050). An "
            "EPANET file with pumps, valves or check valves is refused; its tanks are taken as reservoirs at their lowest levels.",
            "One pipe material and one Hazen-Williams C for the network, or a C entered for a pipe; the minor losses and the velocity "
            "heads are neglected in the balance of energy (interpretation 277).",
            "The demand is drawn at the junctions in proportion to their populations at one rate per head, or as a draw entered for a "
            "junction (an EPANET file's demand at its period of greatest demand, interpretation 281); a negative draw is an inflow.",
            "The values commonly taken (the residual heads by storeys, the least size of a pipe, the velocity) are cited to the manual "
            "as a whole, its clause numbers not confirmed (see the code register).",
        ),
        discipline="water",
        member=False,
        imports=(FileImport("epanet", "EPANET network (INP)", (".inp",), epanet.read_inp),),
        exports=(FileExport("epanet", "EPANET network (INP)", ".inp", "text/plain; charset=utf-8",
                            lambda model, _result, title: epanet.write_inp(model, title)),),
    ),
    simulation.ELEMENT_TYPE: ElementSpec(
        type=simulation.ELEMENT_TYPE,
        title="Extended period simulation",
        description="A network's flows and heads through a day, or up to a week, by EPANET's method: the demands following their "
                    "patterns, service reservoirs filling and emptying, pumps on their curves and valves holding their settings, opened, "
                    "closed and set by controls on levels and times; checked at every time against the residual head for the storeys "
                    "served, the velocity and the least size of a pipe, junctions cut off, tanks standing empty and pumps beyond their "
                    "curves, with each pump's hours, starts and energy; read from an EPANET file and written as one.",
        engine_version=simulation.ENGINE_VERSION,
        code_basis=simulation.CODE_BASIS,
        input_model=simulation.SimulationInput,
        design=simulation.design_network_simulation,
        limitations=(
            f"Up to {simulation.MOST_SOURCES} reservoirs and tanks, {simulation.MOST_JUNCTIONS:,} junctions, {simulation.MOST_PIPES:,} "
            f"pipes, {simulation.MOST_PUMPS} pumps and {simulation.MOST_VALVES} valves, and {simulation.MOST_PERIODS:,} steps, solved in "
            "the request; a simulation whose work would take too long is refused, to be run for a shorter time, at longer steps or by "
            "zones (D101).",
            "Demand-driven: each junction draws its demand whatever its pressure, and a junction cut off from every reservoir and tank "
            "draws nothing; emitters, leakage by pressure and a fire flow are not modelled (interpretations 325, 329).",
            "Tanks as cylinders, a link into a full tank or out of an empty one shut for the while; pumps on head curves at one speed set "
            "by controls (no constant power, speed pattern or variable speed drive), their efficiency one figure each; PRV, PSV, FCV and "
            "TCV valves; simple controls on levels and times, not rule-based controls (interpretations 326 to 328).",
            "Each pipe's loss by Hazen-Williams with its C; the minor losses of pipes and the velocity heads are neglected, a valve's "
            "minor loss counted (interpretation 324). Water quality is not simulated.",
            "The values commonly taken (the residual heads by storeys, the least size of a pipe, the velocity) are cited to the manual as "
            "a whole, its clause numbers not confirmed (see the code register).",
        ),
        discipline="water",
        member=False,
        imports=(FileImport("epanet", "EPANET network (INP)", (".inp",), epanet.read_eps_inp),),
        exports=(FileExport("epanet", "EPANET network (INP)", ".inp", "text/plain; charset=utf-8",
                            lambda model, _result, title: epanet.write_eps_inp(model, title)),),
    ),
    pumps.ELEMENT_TYPE: ElementSpec(
        type=pumps.ELEMENT_TYPE,
        title="Pump selection",
        description="The pumps that lift the design flow from a sump or an intake well into a rising main: the system's curve at the "
                    "lowest and highest water levels against the pump's curve published, the operating points with all the working pumps "
                    "in parallel and with fewer, or in series, checked against the design flow, the curve and the preferred region about "
                    "the best efficiency; the net positive suction head at each, the motor, the standby and the energy. The demand, the "
                    "main and the levels may be taken from designs saved in the project.",
        engine_version=pumps.ENGINE_VERSION,
        code_basis=pumps.CODE_BASIS,
        input_model=pumps.PumpInput,
        design=pumps.design_pump_selection,
        limitations=(
            "Centrifugal pumps alike at their rated speed, on the curve their maker publishes, taken straight between its points and not "
            "beyond them; a variable speed drive, a trimmed impeller, pumps of different sizes together and sets in series run in "
            "parallel are not worked (interpretations 288, 289).",
            "One rising main from one sump or well to a delivery at a fixed level, its losses by the main's formula with its minor losses "
            "as a share; a station's header and a main fed by more than one station are not modelled (interpretation 287).",
            "Steady running only: the surge of a pump's trip is the transmission main's (WAT-010); starting and priming, the sump's "
            "submergence against vortices, the pump house's layout and the switchgear are not designed.",
            "The values commonly taken (the preferred region, the NPSH margin, the velocities, the standby, the motors' ratings) are inputs "
            "or as commonly published, and the manual is cited as a whole, its clause numbers not confirmed (see the code register).",
        ),
        discipline="water",
        member=False,
    ),
    treatment.ELEMENT_TYPE: ElementSpec(
        type=treatment.ELEMENT_TYPE,
        title="Water treatment plant",
        description="The conventional plant for a river's water, its units in series for the design flow of the year Table 2.1 gives "
                    "treatment: a cascade aerator, the alum and its dosing, flash mixers, clariflocculators (paddle flocculation in the "
                    "middle, clarification round it), rapid gravity filters with their underdrains, backwash and troughs, and "
                    "chlorination, each checked against the criteria commonly published from the CPHEEO manual; the plant's capacity "
                    "against the demand through the stages. The demand may be taken from a water demand saved in the project.",
        engine_version=treatment.ENGINE_VERSION,
        code_basis=treatment.CODE_BASIS,
        input_model=treatment.TreatmentInput,
        design=treatment.design_treatment_plant,
        limitations=(
            "One line of units for one flow: the units' hydraulic sizes, the chemicals and the powers. The hydraulic profile through the "
            "plant, the channels and pipes between the units, the sludge and its disposal, the chemical house and the structures of the "
            "units are not designed (D100).",
            "A cascade aerator only; clarification in clariflocculators only: plain sedimentation, separate flocculators and rectangular "
            "clarifiers, tube settlers, slow sand and pressure filters are not designed (interpretations 314, 317, 318, 319).",
            "The doses are entered from jar tests and tests of the filtered water; the units' quality of water (turbidity removed, "
            "bacteria killed) is not predicted (interpretations 315, 322).",
            "The clear water sump that gives the contact time is the service reservoir's design (WAT-020), and the clear water pumps the "
            "pump selection's (WAT-050).",
            "The criteria commonly published from the manual (detention, velocity gradients, rates, media, underdrains, the residual) "
            "are checked, and the limits of the clarifier and filters are inputs; the manual is cited as a whole, its clause numbers not "
            "confirmed (see the code register).",
        ),
        discipline="water",
        member=False,
    ),
    sewer_network.ELEMENT_TYPE: ElementSpec(
        type=sewer_network.ELEMENT_TYPE,
        title="Sewer network",
        description="The gravity sewers of a branched network, designed reach by reach from its heads to its outfalls: the sewage of the "
                    "population each reach serves at its peak factor with the infiltration and other flows, in the design year and the "
                    "first; the least bore that carries the peak within 0.8 of the bore, the slope for the self-cleansing velocities, "
                    "following the ground with the least cover, the inverts and drops at the manholes and the drop connections, and the "
                    "main sewer's longitudinal section; checked against the velocities, the cover, the depth and the spacing of manholes. "
                    "The supply per head may be taken from a water demand saved in the project.",
        engine_version=sewer_network.ENGINE_VERSION,
        code_basis=sewer_network.CODE_BASIS,
        input_model=sewer_network.SewerNetworkInput,
        design=sewer_network.design_sewer_network,
        limitations=(
            f"A branched network of gravity sewers, up to {sewer_network.MOST_MANHOLES} manholes and {sewer_network.MOST_REACHES} "
            "reaches, each manhole drained by one sewer: no loops, no sewers running full under pressure, no rising mains; a pumping "
            "station where the sewers would be too deep is the sewage pumping station's design (SEW-020, to follow).",
            "The sewage per head is a share of the water supplied, with one peak factor for the population each reach serves, the "
            "infiltration per length of sewer or a share of the flow, and other flows entered at their peaks and added "
            "(interpretations 332, 333). The storm water is excluded: the sewers are of a separate system.",
            "Manning's formula with n the same at every depth; circular bores only. A bore entered for a reach is checked, not designed "
            "(interpretations 334, 336).",
            "The slopes are rounded to 1 in a whole number; a reach whose flow is too small for the self-cleansing velocities within the "
            "steepest slope sought for them is flushed (interpretation 335). The manholes' chambers, the drop connections' details and "
            "the quantities are the manhole schedule's (SEW-002), which takes the network as laid.",
            "The ground levels and the populations of the worked example are illustrative. The values commonly published from the manual "
            "(the design period, the peak factors, the velocities, the depth of flow, the spacing of manholes, Manning's n) are cited "
            "to the manual as a whole, its clause numbers not confirmed (see the code register).",
        ),
        discipline="sewerage",
        member=False,
    ),
    sewer_manholes.ELEMENT_TYPE: ElementSpec(
        type=sewer_manholes.ELEMENT_TYPE,
        title="Manhole schedule",
        description="The manholes of a sewer network as laid and its quantities for the estimate: each manhole's invert, depth and the "
                    "drops into it, its chamber by the depth and the largest sewer with the benching beside it, the benching, steps and "
                    "access shaft, the drop connections and the schedule of manholes; the pipes by bore, the trenches' excavation in "
                    "stages of depth, the bedding and backfill, the manholes, covers, steps and drop connections, each a quantity an "
                    "estimate item may take. The manholes and reaches may be taken from a sewer network saved in the project.",
        engine_version=sewer_manholes.ENGINE_VERSION,
        code_basis=sewer_manholes.CODE_BASIS,
        input_model=sewer_manholes.SewerManholesInput,
        design=sewer_manholes.design_sewer_manholes,
        limitations=(
            "The levels are the network's as laid, to the millimetre: each manhole's invert is the sewer's leaving it, at an outfall the "
            "lowest arriving, and a drop connection is made where a sewer arrives more than 0.6 m above the one leaving "
            "(interpretation 340).",
            "The chambers are the sizes IS 4111 (Part 1) gives by the depth, as commonly published, circular, or rectangular to 2.5 m "
            "deep: a larger one where the benching beside the largest sewer asks it, and beyond the sizes given a circular chamber of "
            "the width needed, to be designed for the sewer (interpretation 341). Arch-type and special manholes are not designed.",
            "The benching is at the crown of the sewer leaving; the steps run from the top step to it; a manhole deeper than its working "
            "chamber has an access shaft from the chamber's roof to the cover; the roof slab, the walls and the covers' loads are not "
            "designed (interpretation 342).",
            "The pipes are measured between the manholes' inner faces, the trenches over the same lengths with the ground straight "
            "between the manholes, the walls of the pipes as entered (illustrative by default), vertical or sloping sides, no "
            "shoring, dewatering or reinstatement of roads (interpretations 344, 345).",
            "A manhole's own excavation, concrete, masonry, plaster and benching are left to the estimate's manhole items, priced by the "
            "manhole and its depth; the code's values are cited to it as a whole, its clause numbers not confirmed (see the code "
            "register).",
        ),
        discipline="sewerage",
        member=False,
        takeoff=True,
    ),
    sewage_pumping.ELEMENT_TYPE: ElementSpec(
        type=sewage_pumping.ELEMENT_TYPE,
        title="Sewage pumping station",
        description="The pumping station at a sewer network's outfall: its pumps for the peak of the year 15 years on and its wet well "
                    "for 30, as the manual designs pumping machinery and civil works; the wet well's levels from the incoming sewer's "
                    "invert, the start and stop levels, its plan by the lead pump's cycle and the starts an hour allowed, and the "
                    "sewage's detention; the pumps in parallel on their curve against the rising main's, with every number of them "
                    "running at the wet well's lowest and top water levels, the preferred region and the motor; the rising main's "
                    "velocities and the surge of a power failure; the energy. The inflow, the years and the levels may be taken from a "
                    "sewer network saved in the project.",
        engine_version=sewage_pumping.ENGINE_VERSION,
        code_basis=sewage_pumping.CODE_BASIS,
        input_model=sewage_pumping.StationInput,
        design=sewage_pumping.design_sewage_pumping_station,
        limitations=(
            "Submersible pumps alike, in parallel, standing in the wet well on a flooded suction: the net positive suction head is not "
            "checked; a dry well with its suction pipes, pumps in series and variable speed drives are not designed (interpretation "
            "349).",
            "The pumps' design flow is the peak of their year, straight between the first year's and the design year's; the pumps for "
            "the later years are a selection of their own in the same wet well. The peaks are the network's, the storm water excluded "
            "(interpretation 346).",
            "The wet well's plan holds the lead pump's cycle and the pumps' layout, a least size entered; the screens, the grit "
            "removal, the overflow, the ventilation and the well's structure (IS 3370) are not designed (interpretations 347, 350).",
            "The rising main is one pipe of one bore from the station to the delivery: its profile, air valves and scour valves are "
            "not designed, and the surge of a power failure is Joukowsky's at the station, the protection's limit entered and to be "
            "confirmed by a surge analysis (interpretation 352).",
            "The curve of the worked example is illustrative, not a maker's. The values commonly published from the manual (the design "
            "periods, the detention) and those commonly taken (the velocities, the starts an hour, the standby, the preferred region) "
            "are inputs or cited to the manual as a whole, its clause numbers not confirmed (see the code register).",
        ),
        discipline="sewerage",
        member=False,
    ),
    sewage_treatment.ELEMENT_TYPE: ElementSpec(
        type=sewage_treatment.ELEMENT_TYPE,
        title="Sewage treatment plant",
        description="The activated sludge plant at a sewer network's outfall, for the flows of the year 15 years on as the manual "
                    "designs a treatment plant: the sewage's strength from the loads a head a day or as measured; bar screens in their "
                    "channels, their velocities and head loss; grit channels held at their velocity by proportional weirs, with the "
                    "grit's settling and the weir's profile; primary settling for the conventional process; the aeration tanks by the "
                    "sludge age and the MLSS, the F/M and the detention against the manual's ranges, the return and waste sludge; the "
                    "oxygen, the air and the blowers; the secondary settling tanks by their surface, solids and weir loadings; the "
                    "effluent's BOD and suspended solids against the standards notified for sewage treatment plants; the plant's "
                    "capacity and the year the inflow reaches it. The inflow, the years, the populations and the site's level may be "
                    "taken from a sewer network saved in the project.",
        engine_version=sewage_treatment.ENGINE_VERSION,
        code_basis=sewage_treatment.CODE_BASIS,
        input_model=sewage_treatment.TreatmentInput,
        design=sewage_treatment.design_sewage_treatment_plant,
        limitations=(
            "The units in series for one design flow, the average and the peak of the plant's year straight between the first year's "
            "and the design year's; the modules for the later years are a design of their own (interpretations 354, 365).",
            "The activated sludge process only, conventional or extended aeration, with diffused air: trickling filters, sequencing "
            "batch reactors, moving bed reactors, ponds and other processes are not designed, nor surface aerators. The kinetic "
            "coefficients, the loads a head a day and the diffusers' transfer efficiency of the worked example are illustrative "
            "(interpretations 355, 360, 362).",
            "The effluent's BOD and suspended solids are checked against the standards; its faecal coliforms call for disinfection, "
            "and its nitrogen and phosphorus for nutrient removal, neither designed. The sludge's thickening, digestion and drying are "
            "not designed: the sheet gives the sludge to be handled (interpretations 361, 364).",
            "The channels, tanks and weirs are sized in plan and depth: their levels through the plant (the hydraulic profile), the "
            "inlet and outlet arrangements, the scrapers and the tanks' structure (IS 3370) are not designed (interpretations 356 to "
            "359, 363).",
            "The values commonly published from the manual (the design period, the velocities, the loadings, the ranges of the "
            "processes) are cited to it as a whole, its clause numbers not confirmed, and the standards to their notification as a "
            "whole (see the code register).",
        ),
        discipline="sewerage",
        member=False,
    ),
}


def get_element(element_type: str) -> ElementSpec | None:
    return ELEMENTS.get(element_type)


def element_title(element_type: str) -> str:
    """The element's title for messages ("RCC combined footing"), or its type in words where this installation lacks it."""
    spec = ELEMENTS.get(element_type)
    return spec.title if spec else element_type.replace("_", " ").capitalize()
