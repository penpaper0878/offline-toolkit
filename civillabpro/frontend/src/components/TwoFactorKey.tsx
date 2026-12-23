import ContentCopyOutlined from "@mui/icons-material/ContentCopyOutlined";
import DownloadOutlined from "@mui/icons-material/DownloadOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import type { TwoFactorSetup } from "../api/types";
import { groupSecret, recoveryText } from "../lib/twofactor";
import { useUi } from "../stores/ui";

/** The key for an authenticator app: the steps, the QR code and the key to type in (IDN-015). */
export function KeyView({ setup }: { setup: TwoFactorSetup }) {
  return (
    <>
      <ol className="m-0 pl-5 flex flex-col gap-1 text-[var(--clp-ink-2)]">
        <li>Open an authenticator app on your phone (Google Authenticator, Microsoft Authenticator, FreeOTP or another), and add an account in it.</li>
        <li>Scan this code with it, or type in the key below.</li>
        <li>Enter the six-digit code the app then shows for CivilLabPro.</li>
      </ol>
      <div className="flex flex-wrap items-center gap-4">
        <img src={`data:image/svg+xml;utf8,${encodeURIComponent(setup.qr_svg)}`} alt="QR code of the key for the authenticator app" width={200} height={200} className="rounded" />
        <div className="flex flex-col gap-1">
          <span className="text-[11.5px] text-[var(--clp-ink-3)]">Key, to type in (time-based)</span>
          <code className="text-[14px] tracking-wider select-all" aria-label="Key">{groupSecret(setup.secret)}</code>
        </div>
      </div>
    </>
  );
}

/** Ten recovery codes, shown once, to download or copy. */
export function CodesView({ codes, email, organisation }: { codes: string[]; email: string; organisation: string }) {
  const notify = useUi((s) => s.notify);
  const text = recoveryText(codes, email, organisation, new Date());
  const save = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "civillabpro-recovery-codes.txt" });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); notify("Recovery codes copied", "success"); }
    catch { notify("They could not be copied here: select them and press Ctrl C.", "info"); }
  };
  return (
    <div className="flex flex-col gap-3">
      <Alert severity="warning">Keep these codes somewhere safe, away from the phone. Each signs in once if the phone is lost; they are not shown again.</Alert>
      <ol className="m-0 grid grid-cols-2 gap-x-6 gap-y-1 pl-6 font-mono text-[14px]" aria-label="Recovery codes">
        {codes.map((c) => <li key={c}>{c}</li>)}
      </ol>
      <div className="flex gap-2">
        <Button variant="outlined" startIcon={<DownloadOutlined />} onClick={save}>Download</Button>
        <Button variant="outlined" startIcon={<ContentCopyOutlined />} onClick={copy}>Copy</Button>
      </div>
    </div>
  );
}
