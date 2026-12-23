# SautiNexa

SautiNexa will listen to a live sermon, find the Bible references, and let an operator approve
each verse before it is projected.

This is version 0.10.0. You can set up churches and services, listen to a microphone or mixer, and
read and save a live transcript in English and Kiswahili. It finds the Bible passages that the
speaker names or quotes, shows their exact text for you to approve, and projects what you choose.
Afterwards, it keeps a record of each sermon, which you can search and save as a Word or PDF file.
It also backs up your records, and can put a backup back.
If you want, it keeps a church the same on several computers.
People can have their own accounts, and a phone on the same Wi-Fi can be the remote control.

## Update from an earlier version

This keeps your churches and services. Do the steps in order, and stop if you see red text.

**1. Stop SautiNexa.** Press `Ctrl+C` in its terminal. Download `sautinexa-0.10.0.zip` to your
Downloads folder, and do not open or extract it.

**2. Put the new files over the old ones.** The zip contains no database, so your data stays.

```powershell
Expand-Archive "$HOME\Downloads\sautinexa-0.10.0.zip" C:\Projects -Force
```

It shows no message when it works.

**3. Install the new parts.** Do not skip this step. From 0.7.0 or later it is a small download. From an
older version it also gets the English speech model, about 480 MB. If the internet drops, run it
again and it continues.

```powershell
cd C:\Projects\sautinexa
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup.ps1
```

The last line should be `Setup finished.`

**4. Start it.** It makes sure that there is a backup from today.

```powershell
cd C:\Projects\sautinexa
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\start.ps1
```

The bottom right corner of the dashboard should say Version 0.10.0.

## Listen to a service

1. Choose the service on the left, then the microphone or mixer. Leave the language on Automatic.
2. Press **Start listening**. The first time, the browser asks to use the microphone. Choose Allow.
3. Speak. Words appear after each pause.
4. Press **Stop**. The last words are written before it ends.

**EN** or **SW** beside each line shows its language. A question mark, such as **EN?**, means that
SautiNexa is not certain. If the speaker changes language, a new line starts.

To remove a wrong line, press the bin beside it, then **Delete**. A deleted line cannot be brought
back.

Automatic does more work for English than "English only". If the dashboard keeps saying that it is
behind, and the whole service is in one language, press Stop and choose that language.
With "English only", speech that does not sound like English is left out, and the dashboard says so.

Use Chrome or Edge. Only the words are saved, never the sound. Tell people when a service is being
transcribed, and get the speaker's agreement.

**For fewer wrong words,** put the microphone within about 30 cm of the speaker, or connect the
church mixer with a cable. A laptop's own microphone also hears the room, its echo and the fan. If the
whole service is in one language, choose that language instead of Automatic.

## Approve scripture

Passages appear under **Detected scripture** while you listen, with the newest at the top.

- **Approve** keeps the passage, ready for the projector. **Reject** puts it away. Both can be undone.
- **Check this one**, with a gold border, means that SautiNexa had to guess. Compare it with what
  was said. If it offers other passages after "Or was it", you can press the right one.
- **Edit** lets you type the right passage.
- To add a passage yourself, type it in the box at the top, such as `Yohana 3:16` or
  `Romans 8:28-30`. You can try this without a microphone.
- **English Bible** and **Kiswahili Bible** choose the version. Changing one also changes the
  passages that are still waiting.

The verses always come from the Bibles in SautiNexa. They are never written by AI. To use a version
that is not in the list, see `docs/bible-versions.md`.

## Project scripture

You can try all of this without a projector or a microphone.

1. **Connect the projector.** Press the Windows key and `P` together, and choose **Extend**. Your
   screen keeps the dashboard, and the projector becomes a second screen.
2. In the **Projector** panel, press **Open projector window**. If the browser asks to manage
   windows on all your displays, choose Allow, and the window opens on the projector. Otherwise,
   drag it there.
3. **Click inside that window** to fill the screen. Press `Esc` to leave.
4. Press **Project** beside an approved passage. **Approve and project** does both, and appears only
   when SautiNexa did not have to guess.

| Button | What it does |
| --- | --- |
| The two arrows | Go to the slide or verse before or after. Each shows which verse it brings |
| Hide text | Takes the words away and leaves the background and logo. Show text brings them back |
| Clear | Empties the screen |

Only you change the screen. Listening, new passages, and choosing another Bible never do. The small
picture in the panel shows what the congregation sees. While a passage is on screen, its approval
cannot be undone, so press Clear first.

If you type words instead of a passage in the box at the top, such as `mchungaji wangu`, SautiNexa
lists the verses that have them.

**Slide design and OBS**, at the bottom of the panel, changes the theme, font and text size, and adds
your logo or a background picture. Each church has its own design. Use only pictures that you have
the right to show.

**For a live stream**, open OBS and choose Sources > + > Browser. Paste the address from the panel,
and set the width to 1920 and the height to 1080. The verse appears over your video. OBS must be on
the same computer.

## Keep a sermon record

Choose the service, then press **Sermon record** beside its name. Everything here saves itself.

1. Type the sermon title and the preacher.
2. Press **Suggest topics and key points**. SautiNexa counts words to suggest topics, and picks up to
   five sentences from the transcript that are typical of the whole sermon.
3. Read the suggestions. Change or remove what does not fit, and add your own. Under each key point
   you see whether it is **Word for word from the transcript** or **Written by hand**.
4. Write a summary if you want one. SautiNexa does not write it for you.
5. Under **Save as a file**, press **Word file** or **PDF file**. The transcript is included unless
   you remove the tick. The file goes to your Downloads folder.

The passages that you approved or projected are added by themselves, with their exact text.

**Find a sermon**, at the top, lists every service of the church. Type a word, a topic, a preacher or
a passage. `Warumi 8:28` also finds a service where Romans 8:28 was used in English. With several
words, all of them must be in the same line.

A saved file is no longer protected by SautiNexa. If a transcript has private matters in it, such as
a prayer request, delete those lines or leave the transcript out before you share the file.

## Back up and restore

Press **Settings** at the top. SautiNexa makes a backup on each day that you start it, and
before an update changes the database. It keeps the newest 14 of these. Backups that you make
yourself are never deleted.

- **Back up now** makes one at once, even while SautiNexa is listening.
- **Save a copy** puts the file in your Downloads folder. Copy it to a USB drive every week, because
  the other backups are lost if this computer is lost.
- **Restore** replaces everything, for all churches. It backs up what is there first, so you can go
  back. Press Stop and Clear before you use it.
- **Add a backup file** brings in a file from a USB drive. Use this to move to a new computer.

A backup holds all records and pictures, but not the Bibles and speech models, which come with
SautiNexa. **It is not encrypted.** Anyone who has the file can read the transcripts.

The files are in `C:\Users\<your name>\SautiNexa Backups`. It is outside Documents on purpose, because
Windows often copies Documents to OneDrive. To choose another folder, see `backend/.env.example`.

**If SautiNexa says that its data file is damaged,** run this and type the number of a backup:

```powershell
.\scripts\restore.ps1
```

## People and sign-in

This is off until you turn it on. Until then, anybody at the computer can open everything, as before.

1. Open **Settings**. Under **People and phones**, press **Make the owner's account**.
2. Type your name, a user name, and a password of at least 10 letters or numbers. Write it down.
3. Press **Turn sign-in on**. You are now the owner, and SautiNexa asks everybody to sign in.

Under **People**, press **Add a person** for each helper, and give them their first password yourself.

| Role | What they can do |
| --- | --- |
| Owner | Everything, for every church. Only the owner adds churches, turns the phone connection on or off, connects cloud sync, restores backups and changes speech models |
| Administrator | Everything in their own church, also its name, campuses and people |
| Operator | Runs services, projects, writes sermon records, and connects phones |

A person sees only the churches to which you added them. The projector window and OBS need no
sign-in on this computer. A browser on this computer stays signed in for 30 days after its last use, and
one on another computer for a day. On a shared computer, press **Sign out** when you finish.

Accounts belong to this computer. They are not in backups or cloud sync, so make them again on another
computer.

**If the owner forgets the password,** run this on the church computer:

```powershell
.\scripts\reset-password.ps1
```

## Use a phone as the remote control

The phone and the computer must be on the same Wi-Fi. It needs no internet and no app. The Wi-Fi must
let devices see each other, which some guest networks do not.

**1. Let phones through the Windows firewall.** You do this once. Windows asks for permission.

```powershell
cd C:\Projects\sautinexa
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\allow-phones.ps1
```

It should say `Phones on the same Wi-Fi can now reach SautiNexa.`

**2. Turn it on.** In **Settings**, under **Phones and other computers**, press **Allow phones on this
Wi-Fi**. If Windows asks about Python, choose **Allow**.

**3. Connect the phone.** Press **Connect a phone**, type whose phone it is, and choose what it may do.
Scan the square with the phone's camera and press the link.

**4. Accept the certificate.** The first time, Chrome says "Your connection is not private". The
connection is encrypted, but this computer made its own certificate, and no company vouches for it.
Press **Advanced**, then **Proceed**. Do this only when you have just scanned the square from your own
computer. Chrome can ask again after some days.

The phone then shows the approved passages, and large buttons for the slides. A phone that may also
approve sees the passages that are waiting. If a phone is lost, press **Disconnect** beside its name.

**From another computer** on the same Wi-Fi, open the address in that panel and sign in with an account.
You can prepare services, write sermon records and manage people there. Listening, backups, speech
models and connecting cloud sync stay on the church computer.

None of this can be reached from the internet. Do not open port 8443 on your router.

## Campuses

If the church meets in more than one place, open **Settings** and press **Add campus**. You can then
choose a campus for each service. The pencil beside a service's name changes its name, time or campus.

## Cloud sync

You need this only to use the same church on more than one computer. It is off until you turn it on.
The records go to a private online database from Neon, a company outside Kenya.

**Before you start,** ask the church. Kenya's Data Protection Act protects personal data, and a sermon
can have names, prayer requests and what people believe. Tell people that records are kept abroad,
and ask a lawyer before you offer this to other churches.

**1. Make the database.** Go to https://neon.com and sign up for the Free plan, which needs no bank
card. Press **New Project**, name it `sautinexa`, and choose **AWS Europe (Frankfurt)** as the region. It is
probably the quickest from Kenya, and you cannot change it later.

**2. Copy the connection string.** In the project, press **Connect**, show the password, and copy the line
that starts with `postgresql://`. It opens the whole database, so do not send it to anybody.

**3. Put the church online.** In SautiNexa, open **Settings**, press **Put this church online**, paste the
line, tick the box and press **Put online**. It should say how many records it sent.

**4. Connect another computer.** Press **Connect another computer** and copy the code. On the other
computer, install SautiNexa, open **Settings**, press **I have a connection code** and paste it. The code
is also a password, but it opens only this one church.

After that it works by itself: after you start SautiNexa, about two minutes after you stop working, and
every half hour. It waits while you are listening. Without internet, everything still works.

**When two computers change the same thing:**

| What changed | What happens |
| --- | --- |
| Different parts of a sermon record | Both are kept |
| The same title, preacher, summary, topics or key points | SautiNexa shows both, and you choose |
| Approved or rejected a passage | The latest decision stays |
| A transcript line was deleted | It is deleted everywhere, for good |
| The design of the slides | The version that was online first stays |

If you lose a computer, press Disconnect, then Put this church online with the line from Neon, and
**Make a new code**. The old code stops at once on every computer.

All computers of a church need the same version of SautiNexa. After 0.10.0 has synced, an older one
stops syncing and asks you to update it.

After you restore a backup, sync is paused, so that it cannot undo the restore. Press **Connect again**
when you are ready. Records that are only online then come back, and lines that were deleted stay deleted.

The Free plan has monthly limits. SautiNexa is made to stay inside them, but if a limit is reached, sync
stops until the next month, and your records stay on your computer.

## Look after the speech models

They are on the same page. **Check** reads every file and finds damage, without internet.
**Download** installs a missing or damaged model, and continues if the internet drops. You can remove
the English model to free about 660 MB if you use only Kiswahili. If an old model from an earlier version
is still there, **Clear old model** removes it.

To set up a computer with slow internet, copy the `backend\models` folder from a computer that has it.

## Set up on Windows 11

Do these steps in order. If a step shows red text, stop there and copy the whole message.

**1. Put the folder in a simple place.** Unzip it so that you have `C:\Projects\sautinexa`. Avoid
OneDrive folders, because syncing can lock the database.

**2. Open it in VS Code.** Choose File > Open Folder and pick `sautinexa`. If VS Code asks whether
you trust the authors, choose Yes. If it offers the recommended extensions, choose Install.

**3. Open PowerShell inside VS Code** with Terminal > New Terminal, then type:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

Windows blocks downloaded scripts by default. This allows them in this one window only. You will
see no message, or a question to which you answer `Y`.

**4. Check your computer.**

```powershell
.\scripts\check.ps1
```

You should see five green `OK` lines, for Python, Node.js, npm, Git and PowerShell. A red line
includes the command that installs the missing program. After installing something, close VS Code,
open it again, and repeat steps 3 and 4.

**5. Install SautiNexa's libraries.** This needs internet, and downloads about 775 MB of speech
models, so it can take a while. If the internet drops, run it again and it continues.

```powershell
.\scripts\setup.ps1
```

The last line should be `Setup finished.`

**6. Start it.**

```powershell
.\scripts\start.ps1
```

Your browser opens http://127.0.0.1:5173 and shows "Set up your church". At the bottom left,
Backend should say Connected and Database should say Ready. Press `Ctrl+C` in the terminal to stop.

Next time, you only need steps 3 and 6. In VS Code, `Ctrl+Shift+B` also starts SautiNexa without
step 3.

## Run the tests

```powershell
.\scripts\test.ps1
```

The last line should be `All checks passed.` Tests use a temporary database, not your data.

## Where things are

| Folder or file | What it holds |
| --- | --- |
| `backend/app/` | The Python backend: settings, database tables, and the API |
| `backend/app/speech/` | Finds speech in the audio and turns it into text |
| `backend/app/scripture/` | Finds references and quotations, and checks that they exist |
| `backend/app/presentation/` | Divides passages into slides, and keeps what is on the screen |
| `backend/app/cloud/` | Cloud sync: the online copy, comparing, and joining changes |
| `backend/app/access/` | Accounts, who may do what, and the connection for phones |
| `backend/app/backup.py` | Makes, checks and restores backups |
| `backend/app/sermons/` | Key points, topics, search, and the Word and PDF files |
| `backend/app/scripture/bibles/` | The Bible texts, and `bibles.json` with their licences |
| `backend/models/` | The speech models. Downloaded by setup, and never sent to Git |
| `backend/tools/` | Rebuilds the language table and the Bible files. You do not need it |
| `backend/migrations/` | The history of changes to the database tables |
| `backend/tests/` | Backend tests |
| `backend/data/sautinexa.db` | Your data. Created by setup, and never sent to Git |
| `backend/data/wifi-certificate.pem` | The certificate for phones. Secret, never in a backup or in Git |
| `backend/data/cloud-connections.json` | The codes for cloud sync. Secret, never in a backup or in Git |
| `frontend/src/` | The React dashboard and its tests |
| `scripts/` | The PowerShell commands above |
| `docs/architecture.md` | How the parts fit together, and why |
| `docs/bible-versions.md` | Which Bibles are included, and how to get permission for others |
| `docs/phase-1-report.md` to `docs/phase-8-report.md` | What was built and tested in each phase |

With SautiNexa running, http://127.0.0.1:8000/docs lists every backend address and lets you try it.
That page needs internet, because it loads its design from another website.

## Change a database table

Edit `backend/app/models.py`, then run these from the `backend` folder:

```powershell
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe the change"
.\.venv\Scripts\python.exe -m alembic upgrade head
```

The first command writes a new file in `migrations/versions`. Read it before you run the second.
