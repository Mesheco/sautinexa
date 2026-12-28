# Security and privacy

This describes version 0.15.0. No independent person has checked the security yet.

## Where information is

| Information | Where it is | Leaves the laptop? |
| --- | --- | --- |
| Sound | In memory, until it is written as words | Never. It is not saved |
| Transcripts, verses, records | SQLite file on the laptop | Only with cloud sync or a backup file that somebody moves. Helpers who sign in over the Wi-Fi can see their own church |
| Learners' nicknames and results | The same file | Never synced. They are in backups |
| Accounts | The same file. Passwords only in scrambled form (scrypt) | Not in backups, never synced |
| Codes for cloud sync, and the certificate for phones | Files on the laptop | Not in backups, not in Git |

## Who can do what

- Each address of the backend has a rule for who may use it. An address without a rule is refused, and an automatic test checks that every address has one.
- A person sees only the churches to which they were added. Tests check that one church cannot open another's records.
- Wrong passwords are limited. The owner can see a list of recent sign-ins.
- Backups, speech models and cloud codes can be reached only at the church computer.
- The phone connection is encrypted with the laptop's own certificate.

## What needs internet

The first download of speech models, cloud sync if it is on, and nothing else. Listening, presenting, records and lessons work offline.

## Known limits

| Limit | What to do today | What we plan |
| --- | --- | --- |
| Records on the laptop are not encrypted | Use a Windows password, and do not share the account | Encrypt private notes when they are added |
| Backups are not encrypted | Keep the backup folder and USB drives safe | Encrypted backups with a recovery code, as the next work |
| Everything is open until the owner makes an account | Make the owner's account first | The Pastor's Desk will need accounts |
| There is no second step at sign-in | Use long passwords | To be decided |
| A single press cannot export or delete everything about one person | Delete learners and transcript lines in the program | A page for export and deletion |
| Children's information | Use nicknames, and ask a parent or guardian | A date for automatic deletion, and advice from a lawyer |

## Rules we keep

- Sound is not recorded or stored without clear permission.
- Church information is never used to train a model without clear permission.
- Bible text comes only from stored Bibles.
- Passwords and codes are never written in the source code.
