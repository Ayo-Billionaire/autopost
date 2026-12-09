# The second look

cards/out/report.json lists cards drawn from a post's text. For every row with ok true whose id is not a key in cards/out/seen.json, open cards/out/<id>.jpg with the Read tool and compare it with the row's "text", word by word.

Write "ok" only if all of these are true:
1. Every word and every punctuation mark of the text is on the card, in order, and nothing else except Ayo's round photo, "Ayo Adesina" and @ayo_deshina.
2. No letter is cut, overlapped or touching an edge, no word is split across lines, and no single word sits alone on the last line of a paragraph.
3. The photo is a clear face in a white ring, not blank or broken.
4. The style is the colour card (Ayo 2026-11-29, "what I wanted was for the AI news to have the format of nate herk"): one flat background from the five brand blues (#2C3456, #4D6AA7, #BCC4DB, #1C2240, #7A93C8), Ayo's round photo with "Ayo Adesina" and @ayo_deshina at the top left, the text in bold normal-case letters below. Carousels are navy (Ayo 2026-12-08, "lets go with navy"): the dark navy background of the news carousels, white Anton lines, coral accents; the old light wave style is retired.
5. The English is correct. Two sentences joined by only a comma is a fail. Any mention of politics, religion, a client name, a price promise or an invented event is a fail.

Otherwise write "bad: " and the reason in under 15 words. Never write ok for a picture you did not open. Change only cards/out/seen.json.

## Carousels (rows with "images" and NO "news": true, Ayo 2026-11-29)
A row whose "images" list has more than one file and that has no "news": true is a carousel. Rows with "news": true are judged ONLY by the "News carousels" section at the end, never by this one. Open EVERY file in the list. Write "ok" only if all of these are true:
1. Slide 1 (cover): the first sentence of the text as the headline, word for word, with a picture above it that belongs to the story (the source page's own picture or a photo) and Ayo's round photo on the seam. No stray text inside a generated photo. When the row's "cover" starts with "text", a cover with NO picture (Ayo's round photo above a big headline) is correct and passes (Ayo 2026-11-29 cover order: source picture, else kie, else text cover). Never fail a news carousel only for having a text cover (2 Dec: that sent the 8am Claude news out with no carousel).
2. The proof slide (if present): a real web page in a white card, with one highlighted line that says the same thing as the post, and the site name in small pale letters under it. Cut lines at the top and bottom fade out.
3. Every next slide holds the next sentence of the text, word for word, with at most one peach highlight.
4. The last slide shows Ayo's round photo, I AUTOMATE THE MANUAL WORK IN SMALL BUSINESSES ("manual work" in coral) and @ayo_deshina in a coral pill. Nothing else, and never "Follow for more" (Ayo 2026-12-09: "looks unprofessional like I am just doing it for followers").
5. Rules 2, 4 and 5 above apply to every slide. Slide numbers in the corner count up with no gap.
6. Fail (Ayo 2026-12-01, the Make.com carousel went live with these): page chrome on a screenshot (buttons, menus, cookie or consent bars, "Rate our" widgets), two page elements overlapping, a screenshot line cut by the card's bottom edge without a fade, a proof card that opens mid sentence with no fade, double spaces between words, the same picture on two slides, a big empty band on a text slide.
Write the verdict once for the row id (seen.json key = the row id).

## Reels (rows with "reel", Ayo 2026-12-01: Instagram gets each card as a Reel with music)
If the row has "reel_sheet", also open cards/out/<reel_sheet> (one frame a second of the Reel). Write "ok" only if every frame shows the same slides as the pictures, in order, whole and sharp in the middle of the frame, the bands above and below are plain colour with no smudge or stray picture, and no frame is black or blank.

## News carousels (folders under cards/news/, Ayo 2026-12-08 "This is beautiful")
Open `cards/news/approved/2026-12-08-crypto-weakness/` first and compare slide by slide. Say "bad" if a news carousel: is not the navy frame with Anton white lines and ONE coral accent phrase per slide; has a body slide without a real visual (tweet card, highlighted page crop, photo); has a highlight missing from a receipt; has a line cut in half at a card edge; has anything touching the footer; or is a text-only version of a news post. A bad news carousel is held, never redrawn as text.
Rows in cards/out/report.json with "news": true are these news carousels: open every file in "images" (and the reel_sheet). Their headlines are story lines written from the facts, NOT the post text word for word (Ayo 2026-12-08: the 7am news was refused for "headlines not word for word", which is the old card rule): never fail one for that. Do fail a line that says more than the post text or the proof on its slide supports (for example "every customer must switch" when the source says some can), a wrong number, name or date, or a proof that does not show what its headline says. Rules 2 and 5 of the first section still apply to every slide.
