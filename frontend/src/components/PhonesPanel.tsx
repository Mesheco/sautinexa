import { Smartphone } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import {
  changeNetwork,
  type Church,
  disconnectPhone,
  getNetwork,
  invitePhone,
  listPhones,
  type Network,
  type Phone,
  type PhoneCode,
  type PhoneRole,
} from "../api";
import { useSession } from "../session";
import { Field } from "./EntryForm";
import { Panel } from "./Panel";
import { useTask } from "./useTask";

const LOOK_EVERY_MS = 3000;
const ROLES: Record<PhoneRole, string> = {
  remote: "Changes slides",
  approver: "Approves and changes slides",
};
const formatDay = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });

/** Lets phones on the same Wi-Fi in, one by one. */
export function PhonesPanel({ church }: { church: Church }) {
  const { owner, away } = useSession();
  const [network, setNetwork] = useState<Network | null>(null);
  const [phones, setPhones] = useState<Phone[]>([]);
  const [asking, setAsking] = useState(false);
  const [code, setCode] = useState<PhoneCode | null>(null);
  const [before, setBefore] = useState<string[]>([]);
  const [which, setWhich] = useState(0);
  const { busy, problem, run } = useTask();

  useEffect(() => {
    let stopped = false;
    const look = () =>
      Promise.all([getNetwork(), listPhones(church)]).then(
        ([found, connected]) => {
          if (stopped) return;
          setNetwork(found);
          setPhones(connected);
        },
        () => undefined, // it looks again soon
      );
    look();
    const timer = setInterval(look, LOOK_EVERY_MS);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [church]);

  const arrived = code && phones.find((phone) => !before.includes(phone.id));
  const link = code?.links[which] ?? code?.links[0];

  function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    run(async () => {
      setBefore((await listPhones(church)).map((phone) => phone.id));
      setCode(
        await invitePhone(church, String(values.get("name")), values.get("role") as PhoneRole),
      );
      setAsking(false);
      setWhich(0);
    });
  }

  return (
    <Panel title="Phones and other computers" small>
      <div className="space-y-3 px-4 py-3">
        <p>
          A phone on the same Wi-Fi can be the remote control for the projector. People with an
          account can also open this dashboard on another computer.
        </p>
        {network?.on ? (
          <p>
            <span className="text-ok">On.</span> On another computer, open{" "}
            <span className="select-all wrap-anywhere">{network.addresses[0] ?? "(no Wi-Fi)"}</span>{" "}
            and sign in.
          </p>
        ) : (
          network && <p className="text-muted">Off. Nothing outside this computer can connect.</p>
        )}
        {network?.problem && (
          <p role="alert" className="text-alert">
            {network.problem}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          {network?.on && !asking && !code && (
            <button className="button-primary py-1.5" onClick={() => setAsking(true)}>
              Connect a phone
            </button>
          )}
          {network && owner && !away && (
            <button
              className="button-quiet"
              disabled={busy}
              onClick={() =>
                run(async () => {
                  setNetwork(await changeNetwork(!network.on));
                  setCode(null);
                  setAsking(false);
                })
              }
            >
              {network.on ? "Turn off" : "Allow phones on this Wi-Fi"}
            </button>
          )}
          {network && !network.on && !(owner && !away) && (
            <p className="text-muted">The owner can turn this on, at the church computer.</p>
          )}
        </div>
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
      </div>

      {asking && (
        <form onSubmit={invite} className="space-y-3 border-t border-line px-4 py-3">
          <Field label="Whose phone is it?" name="name" autoComplete="off" autoFocus />
          <label className="block">
            <span className="mb-1.5 block font-medium">What may it do?</span>
            <select name="role" className="field" defaultValue="remote">
              <option value="remote">Change slides, with approved passages only</option>
              <option value="approver">Also approve, reject and add passages</option>
            </select>
          </label>
          <div className="flex gap-3">
            <button className="button-primary" disabled={busy}>
              Show the code
            </button>
            <button type="button" className="button-quiet" onClick={() => setAsking(false)}>
              Cancel
            </button>
          </div>
        </form>
      )}

      {code && link && (
        <div className="border-t border-line px-4 py-3">
          {arrived ? (
            <p role="status" className="text-ok">
              The phone of {arrived.name} is connected.
            </p>
          ) : (
            <div className="flex flex-wrap gap-5">
              <img src={link.square} alt="Square code to scan" className="size-56 rounded-md" />
              <ol className="min-w-56 flex-1 list-decimal space-y-2 pl-5">
                <li>Connect the phone to the same Wi-Fi as this computer.</li>
                <li>Open its camera, point it at the square, and press the link.</li>
                <li>
                  The first time, the phone says that the connection is not private. That is because
                  this computer made its own certificate. Press <strong>Advanced</strong>, then{" "}
                  <strong>Proceed</strong>.
                </li>
                <li className="text-muted">
                  Or open <span className="wrap-anywhere">{link.address}</span> and type{" "}
                  <strong className="text-ink">{code.code}</strong>
                </li>
              </ol>
            </div>
          )}
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <button className="button-quiet" onClick={() => setCode(null)}>
              {arrived ? "Done" : "Close"}
            </button>
            {!arrived && code.links.length > 1 && (
              <button
                className="button-quiet"
                onClick={() => setWhich((which + 1) % code.links.length)}
              >
                The phone cannot open it, try another address
              </button>
            )}
            {!arrived && <span className="text-muted">It works once, for five minutes.</span>}
          </div>
        </div>
      )}

      {phones.length > 0 && (
        <ul aria-label="Connected phones">
          {phones.map((phone) => (
            <li
              key={phone.id}
              className="flex flex-wrap items-center gap-3 border-t border-line px-4 py-2"
            >
              <Smartphone size={15} className="text-muted" aria-hidden />
              <span className="min-w-0 flex-1 wrap-anywhere">
                {phone.name}{" "}
                <span className="text-muted">
                  {ROLES[phone.role]}, since {formatDay.format(new Date(phone.created_at))}
                </span>
              </span>
              <button
                className="button-quiet"
                aria-label={`Disconnect ${phone.name}`}
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    await disconnectPhone(church, phone);
                    setPhones(await listPhones(church));
                  })
                }
              >
                Disconnect
              </button>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
