import { createContext, type ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { getSession, type Level, LEVELS, type Session, SIGNED_OUT } from "./api";
import { PhoneCodePage } from "./components/PhoneCodePage";
import { SignInPage } from "./components/SignInPage";
import { Welcome, WelcomeCard } from "./components/Welcome";

const TRY_AGAIN_MS = 3000;

interface Known extends Session {
  /** May this person do this in the church? */
  may: (need: Level, churchId?: string) => boolean;
  update: (session: Session) => void;
}

const Current = createContext<Known | null>(null);

export function useSession(): Known {
  const session = useContext(Current);
  if (!session) throw new Error("useSession needs a SessionGate around it");
  return session;
}

interface Props {
  /** For the remote control, which connects with a code. */
  phone?: boolean;
  /** For the Pastor's Desk, which has its own sign-in page. */
  desk?: boolean;
  /** Shown until the backend has answered. */
  waiting?: ReactNode;
  children: ReactNode;
}

/** Shows what is inside only to somebody who is signed in, and asks the others to sign in. */
export function SessionGate({ phone, desk, waiting, children }: Props) {
  const [session, setSession] = useState<Session | null>(null);
  const [problem, setProblem] = useState("");

  const load = useCallback(
    () =>
      getSession().then(
        (found) => {
          setSession(found);
          setProblem("");
          return true;
        },
        (error: Error) => {
          setProblem(error.message);
          return false;
        },
      ),
    [],
  );

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const attempt = async () => {
      if (!(await load()) && !stopped) timer = setTimeout(attempt, TRY_AGAIN_MS);
    };
    attempt();
    window.addEventListener(SIGNED_OUT, load);
    return () => {
      stopped = true;
      clearTimeout(timer);
      window.removeEventListener(SIGNED_OUT, load);
    };
  }, [load]);

  if (!session && waiting) return waiting;
  if (!session)
    return (
      <p role={problem ? "alert" : undefined} className="m-auto p-6 text-center text-muted">
        {problem ? "SautiNexa does not answer. Trying again…" : "Starting SautiNexa…"}
      </p>
    );
  if (!session.signed_in)
    return (
      <main className="flex min-h-dvh flex-col">
        <Welcome>
          <WelcomeCard>
            {phone ? <PhoneCodePage onDone={setSession} /> : <SignInPage desk={desk} onDone={setSession} />}
          </WelcomeCard>
        </Welcome>
      </main>
    );

  const may = (need: Level, churchId?: string) => {
    if (session.owner) return true;
    const levels = churchId ? [session.churches[churchId]] : Object.values(session.churches);
    return levels.some((level) => level && LEVELS.indexOf(level) >= LEVELS.indexOf(need));
  };
  return <Current value={{ ...session, may, update: setSession }}>{children}</Current>;
}
