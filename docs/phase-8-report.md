# Phase 8 report: web page, phone remote, people and campuses

23 December 2026, version 0.10.0

## What is new

- **People and sign-in:** an owner, administrators and operators. Off until the owner makes an account.
- **Phone remote:** scan a square, then change slides from the phone. A phone can also be allowed to
  approve passages.
- **The dashboard on another computer** on the same Wi-Fi, for services, records, people and campuses.
- **Church details and campuses,** and changing a service's name, time or campus.
- **A list of who signed in,** and what changed with people, phones and backups.
- `allow-phones.ps1` for the Windows firewall, and `reset-password.ps1` for a forgotten password.
- Two new libraries, cryptography and segno, and six new tables.
- Database updates now happen in one step, so a power cut during one leaves the old data.

## Test results

On Linux with Python 3.13, Node.js 22, PowerShell 7.6 and Chrome. **Not run on Windows, on a real phone,
or on a real Wi-Fi.** The phone was a phone-sized Chrome window on the same computer.

| Check | Result |
| --- | --- |
| Backend tests, with cloud sync on real PostgreSQL 16 too | 420 passed, 18 not run because they need the speech models, which did not change |
| Dashboard tests | 57 of 57 passed |
| Python style, TypeScript check and dashboard build | Passed |
| Asked for every address without signing in, as each role, and as each kind of phone | Each got only what the rules allow |
| A person of one church asked for another church's records | Refused, as if the church did not exist |
| Guessing passwords and phone codes | Stopped after 8 tries for five minutes, and the church computer could still sign in |
| Requests from another website, or pretending to be the church computer | Refused |
| A browser that does not know the certificate | It showed the warning and sent nothing |
| Chrome: scan code, project from the phone | On the dashboard after about 0.1 seconds, on one computer |
| Disconnected the phone | It lost the screen within 5 seconds |
| Records of version 0.9.0, updated | Kept |

`allow-phones.ps1` was only checked for typing mistakes, because Linux has no Windows firewall.

## Known limitations

- Phones show a certificate warning the first time. Somebody on the same Wi-Fi who imitates the church
  computer at that moment would not be noticed.
- The remote is a web page. An Android app is not built.
- iPhones are untested.
- It works only on the same Wi-Fi, not from home. That would need a server on the internet, which the
  church must choose and agree to.
- Accounts are separate on each computer.
- If the computer gets another address from the Wi-Fi, connect the phone again.
- The data file is not encrypted. Protect the Windows account with a password.
- This was our own testing. Phase 9 plans a security assessment by somebody else.

## Next task

Try it on the church computer with a real phone. Then Phase 9: a pilot in a real service.
