# Roles and permissions

## Today, in version 0.17.0

| Role | What they can do |
| --- | --- |
| **Owner** | Everything, for every church. Adds churches, and controls phones, cloud sync, backups and speech models |
| **Administrator** | Everything in their own church, also its name, campuses and people |
| **Pastor** | Everything an operator can, and prepares sermons on the Pastor's Desk |
| **Operator** | Runs services, presents, writes sermon records, makes lessons and sees results, connects phones |
| **Phone that approves** | Approves and presents verses |
| **Phone remote** | Presents verses that were already approved |

Today's roles are a ladder: each one can do everything that the roles below it can do. A learner has only a nickname, not an account.

**The Pastor's Desk is different.** Owners, administrators and pastors each have a desk, but every person finds only
their own sermons. Nobody else can open, change or even count them, whatever their role.

## Planned, not built

Each role is a starting set. An administrator could add or remove single permissions for one person.

| Permission | Administrator | Senior pastor | Associate pastor | Researcher | Media operator | Teacher | Learner |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Manage people and roles | Yes | Invite only | | | | | |
| Settings, backups, activity record | Yes | | | | | | |
| Write own sermon drafts | | Yes | Yes | | | | |
| Read somebody else's draft | | If shared | If shared | If assigned | | | |
| Read private notes | | Own only | Own only | Own only | | | |
| Comment and add research | | Yes | Yes | If assigned | | | |
| Approve a sermon | | Yes | | | | | |
| See approved sermons | Yes | Yes | Yes | Yes | Yes | Yes | |
| Run the live service and projector | Yes | Yes | Yes | | Yes | | |
| Make lessons and quizzes | | Yes | Yes | | | Yes | |
| Approve lessons | | Yes | If allowed | | | If allowed | |
| See learners' results | | Yes | If allowed | | | Own classes | Own only |

- **An administrator would not see private notes.** Managing accounts is not a reason to read a pastor's drafts.
- **Today's people would keep their access.** An operator would become a media operator who can also make lessons, as now.
