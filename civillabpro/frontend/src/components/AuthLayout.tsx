import type { ReactNode } from "react";

/** The frame of the pages reached without a session (sign-in, forgotten password, set a password): the brand panel on wide
 * screens and the form beside it. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-full grid lg:grid-cols-[minmax(0,1fr)_460px]">
      <div className="hidden lg:flex flex-col justify-between p-12 bg-[#0f172a] text-slate-100">
        <div className="flex items-center gap-3"><img src="/icon.svg" alt="" className="h-8 w-8" /><span className="text-lg font-semibold tracking-tight">CivilLabPro OS</span></div>
        <div className="max-w-lg">
          <h1 className="text-3xl font-semibold leading-tight tracking-tight m-0">One workspace for design, estimation, testing and site.</h1>
          <p className="mt-4 text-slate-300 text-[15px] leading-relaxed">Calculations to Indian Standards with every line traced to its clause, checked by a second engineer and issued as reports, schedules and drawings.</p>
          <ul className="mt-6 space-y-2 text-slate-300 text-sm list-none p-0">
            <li>IS 456:2000 member design with bar bending schedules</li>
            <li>PDF calculation reports, Excel schedules and DXF drawings</li>
            <li>Roles, approvals and an audit trail for every project</li>
          </ul>
        </div>
        <div className="text-xs text-slate-500">Design aids do not replace the judgement of a qualified engineer.</div>
      </div>
      <div className="flex items-center justify-center p-8 bg-[var(--clp-panel)]">
        <div className="w-full max-w-sm">{children}</div>
      </div>
    </div>
  );
}
