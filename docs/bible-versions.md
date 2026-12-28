# Bible versions

Checked on 22 December 2026, and the last five English Bibles on 28 December 2026. This is general information, not legal advice. Before you sell
SautiNexa, ask a lawyer to confirm it.

## Included

| Version | Language | Terms |
| --- | --- | --- |
| King James Version (KJV) | English | Public domain. In the United Kingdom, printing it needs permission |
| Berean Standard Bible (BSB) | English, modern | Public domain |
| World English Bible (WEB) | English, modern | Public domain. Keep the name only for the unchanged text |
| American Standard Version (ASV, 1901) | English | Public domain |
| Young's Literal Translation (YLT) | English, very close to the Hebrew and Greek | Public domain |
| Darby Translation (DBY) | English | Public domain |
| Revised Version (RV, 1895) | English | Public domain |
| Webster Bible (WBS) | English, a revision of the King James | Public domain |
| Free Bible Version (FBV) | English, modern and simple | CC BY-SA 4.0, © 2018 Dr. Jonathan Gallagher. Commercial use is allowed with the copyright notice |
| Neno: Bibilia Takatifu (Biblica, 2015) | Kiswahili | CC BY-SA 4.0. Commercial use is allowed with the copyright notice |

All ten were downloaded from eBible.org. The last five English ones are for reading and comparing. You can
choose and present them, but listening does not search them for quotations. Psalm titles, such as "A Psalm of David", are part of verse
1 there, so they are shown with it.

## Popular versions that need permission

SautiNexa does not include these. Permission to quote some verses in a book or a church bulletin does
not cover a whole Bible inside a product that is sold.

| Version | Who to ask | What we found |
| --- | --- | --- |
| Swahili Union Version (Biblia ya Muungano) | Bible Society of Kenya and Bible Society of Tanzania | The Revised Union Version is marked © 2013 by both. We found no public price or form |
| NIV | Biblica, biblica.com/permissions | Biblica handles electronic rights outside the USA and Canada. API.Bible does not offer the NIV for commercial use |
| NKJV | HarperCollins Christian Publishing, harpercollinschristian.com/permissions | A whole Bible in an app needs a licence and a fee |
| NLT | Tyndale, tyndale.com/permissions | Ask for terms for a whole Bible in software |
| ESV | Crossway, crossway.org/permissions | Ask for terms for a whole Bible in software |

API.Bible, run by the American Bible Society, sells commercial licences for some copyrighted versions.
Its rules ask you to refresh saved text at least every 30 days, so a church computer that stays
offline for longer would not meet them.

When you write to a publisher, say that SautiNexa is commercial software that stores the whole text
on church computers, works offline, and shows verses on a projector, and say how many churches you
expect.

## Checked and left out

- **Neno: Maandiko Matakatifu (Biblica, 2024)**, free. It uses "Isa" for Jesus and "Mwenyezi Mungu"
  for the LORD, which most churches here do not use.
- **Biblia Takatifu, Unlocked Literal Bible (Door43)**, free. Some verses have typing mistakes and
  translators' notes inside the text, which would appear on the screen.

- **NET Bible.** eBible.org gives it an "other licence", so ask its publisher first.
- **Literal Standard Version**, free. Its text file has signs inside the verses, which would appear on the screen.
- **Geneva Bible (1599) and Douay-Rheims**, free. The first has old spelling, such as "heauen". The second
  numbers many Psalms in another way, so the wrong Psalm could appear.
- **Bible in Basic English**, free on eBible.org, but we could not confirm this for every country.

Biblica also offers whole Bibles in Kikuyu and Dholuo under CC BY-SA. SautiNexa does not show those languages yet.

## Add a version after you get permission

1. Make a text file with one verse on each line: book number (1 to 66), chapter, verse and text, with
   a Tab between them. Save it as UTF-8 in `backend/app/scripture/bibles/`.
2. Add an entry to `bibles.json` in the same folder, with the licence text that the publisher asks for.
3. Start SautiNexa again.
