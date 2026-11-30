// StrumBook's FTR layout. docs/layout.md explains each page, its rules and the values
// below that control it; keep it in step. A song library: title page, index, songs
// with chord diagrams, Reference (chord shapes, notes in each chord), credits. A set
// list: title page, running order, then each set's break page and songs; the index,
// Reference and credits are optional.
// All content arrives as JSON in sys.inputs.data, from strumbook/render.py.
// In "measure" mode it lays out each song at every step of the fit, with and without
// diagrams, and reports their page spans as <pages> metadata for render.py to read back.
#let data = json(bytes(sys.inputs.data))
#let measuring = sys.inputs.at("mode", default: "book") == "measure"

#let red = rgb("#b3261e")
#let ink = rgb("#202124")
#let muted = rgb("#6b7280")
#let faint = rgb("#c9ccd1")
#let rule = rgb("#e3e5e8")

#let body-size = 13pt
#let body-leading = 0.65em
#let page-w = 210mm
#let side = 16mm
#let top-m = 19mm // song pages: the title line sits in the header, above this
#let bottom-m = 26mm
#let strip-h = 11mm // scripts/fit_report.py's STRIP_TOP sits between the strip and bottom-m

#set document(title: data.title)
#set page(paper: "a4")
#let float-mid = data.mid_word == "above"
// Atkinson Hyperlegible has no sharp or flat signs (♯ ♭), so they come from Libertinus
// Serif, which Typst bundles.
#set text(
  font: ("Atkinson Hyperlegible", "Libertinus Serif"), size: body-size, fill: ink, lang: "en",
)
// Lines in a paragraph are `leading` apart; lyric lines are paragraphs of their own.
#let line-gaps(leading) = (leading: leading, spacing: if float-mid { leading + 0.5em } else { leading })
#set par(..line-gaps(body-leading))
// Headings exist for bookmarks and link targets; titles are drawn by hand.
#show heading: none

// The small red capitals above each section's big heading.
#let kicker(t) = text(9pt, weight: "bold", fill: red, tracking: 0.12em, t)

// Chord names are outlined SVGs, so they never enter the text layer. Python
// supplies each one's size, which saves Typst measuring them. A diagram shared by
// several names (Bdim7, Ddim7, Fdim7) stacks them, one per line.
// Song diagrams are about half the old 15mm cell, so the lyrics get the width (the
// Reference charts draw `diagram()` at 85%); their labels shrink less, to about 6.3pt.
#let diagram-w = 8.5mm
#let song-scale = diagram-w / 15mm
#let images(style, max-w, size: 1) = data.chords.at(style).pairs().map(((name, f)) => (
  name,
  image(bytes(f.svg), format: "svg", width: calc.min(f.w * size * 1pt, max-w)),
)).to-dict()
#let label-images = images("label", diagram-w, size: 0.7)
// `x` points at body-size, scaled with the lyrics when the fit makes them smaller.
#let at-size(x) = x / body-size.pt() * 1em
#let inline-images = data.chords.inline.pairs().map(((name, f)) => (
  name,
  image(bytes(f.svg), format: "svg", width: at-size(f.w)),
)).to-dict()
// Inline SVGs run from cap height to baseline at 9.5pt, so their height gives the
// font's cap-height ratio; the lyric's capitals are that ratio of the lyric size.
#let lyric-cap = if data.chords.inline.len() > 0 {
  1em * data.chords.inline.values().first().h / 9.5
} else { 0pt }

// ---------- song text ----------

// Chord tops line up with the lyric's capitals. A chord inside a word
// ("a[D]wakes") sits inline like the rest, which splits the word for search, or
// with --mid-word-chords above floats over the join, so the word stays whole.
#let inline-chord(name, mid) = {
  let f = data.chords.inline.at(name)
  let img = inline-images.at(name)
  if mid and float-mid {
    box(width: 0pt, place(bottom + center, dy: -lyric-cap - 1.5pt, img))
  } else {
    box(baseline: -(lyric-cap - at-size(f.h)), img)
    h(0.18em)
  }
}

// An empty line is a blank line inside a chorus: a small gap.
#let lyric-line(segments) = if segments.len() == 0 { v(0.5em) } else {
  par(hanging-indent: 1.2em, {
    for s in segments {
      if s.chord != "" { inline-chord(s.chord, s.mid) }
      s.text
    }
  })
}

#let block-gap = (if float-mid { 2em } else { 1.2em }) - 3pt
// A verse or chorus stays on one page, unless it's too long to fit on one.
#let max-unbroken-lines = 16
#let chorus-label = text(at-size(10), style: "italic", fill: muted)[Chorus]
#let chorus-rule(body) = block(stroke: (left: 2pt + rule), inset: (left: 10pt, y: 2pt), body)
// A repeated chorus, collapsed: its label alone, beside the chorus rule.
#let chorus-marker = chorus-rule(chorus-label)
#let verse(b, collapse) = {
  let body = b.lines.map(lyric-line).join()
  // Count lyric lines only: a chorus's gaps (#59) don't count.
  let breakable = b.lines.filter(l => l.len() > 0).len() > max-unbroken-lines
  block(breakable: breakable, above: block-gap, below: block-gap, if b.repeat and collapse {
    chorus-marker
  } else if b.chorus {
    chorus-rule({
      block(below: 0.5em, chorus-label)
      body
    })
  } else { body })
}

// ---------- chord diagrams ----------

#let diagram(frets) = {
  let sx = 3.6mm
  let fy = 3.6mm
  let rows = 5
  let r = 1.3mm
  box(width: 3 * sx, height: rows * fy, {
    for i in range(4) {
      place(line(start: (i * sx, 0pt), end: (i * sx, rows * fy), stroke: 0.6pt + muted))
    }
    for j in range(1, rows + 1) {
      place(line(start: (0pt, j * fy), end: (3 * sx, j * fy), stroke: 0.6pt + muted))
    }
    place(line(start: (0pt, 0pt), end: (3 * sx, 0pt), stroke: 2.2pt + ink))
    for (i, f) in frets.enumerate() {
      if f > 0 {
        place(dx: i * sx - r, dy: (f - 0.5) * fy - r, circle(radius: r, fill: ink))
      }
    }
  })
}

#let chord-box(d) = box(width: diagram-w, align(center, stack(
  spacing: 1.2mm,
  stack(spacing: 0.8mm, ..d.names.map(n => label-images.at(n))),
  scale(song-scale * 100%, reflow: true, diagram(d.frets)),
)))

#let diagram-column(song, cols) = stack(
  spacing: 3mm,
  align(center, text(7.5pt, fill: muted, tracking: 0.12em, data.tuning.letters)),
  grid(columns: cols, column-gutter: 2mm, row-gutter: 3mm, ..song.diagrams.map(chord-box)),
)

// ---------- link strip ----------

#let index-icon = stack(spacing: 1.1mm, ..range(3).map(_ => line(length: 4.2mm, stroke: 1.2pt + ink)))
#let ref-icon = grid(columns: (1.3mm,) * 3, rows: (1.3mm,) * 3, stroke: 0.8pt + ink)

// Cells come from render.py: index (or running order), letters or set names, and
// reference. Every cell is the same size. Empty letters are grey and jump onwards.
#let strip(current) = {
  let w = (page-w - 2 * side) / data.strip.len()
  let cell(body, active) = box(width: w, height: strip-h, {
    // A long set name wraps; past two lines it's cut off, not spilt out of the strip.
    let inner = box(width: w - 2mm, align(center, body))
    place(center + horizon, context {
      let room = strip-h - 3mm
      if measure(inner).height <= room { inner } else {
        box(height: room, clip: true, align(top, inner))
      }
    })
    if active { place(bottom + center, rect(width: 75%, height: 2pt, fill: red)) }
  })
  grid(
    columns: (w,) * data.strip.len(),
    ..data.strip.map(c => {
      let active = current == c.key
      let icon = c.at("icon", default: none)
      let body = if icon == "index" { index-icon } else if icon == "ref" { ref-icon } else {
        let colour = if active { ink } else if c.at("dim", default: false) { faint } else { muted }
        let size = if c.text.len() == 1 { 10.5pt } else { 9pt }
        text(size, weight: if active { "bold" } else { "regular" }, fill: colour, c.text)
      }
      link(label(c.target), cell(body, active))
    }),
  )
}

// The page number, top right, links back to the song's index or running order entry
// (`back`).
#let page-furniture(current, back: none) = {
  let number = text(15pt, weight: "bold", fill: red, context counter(page).display())
  if back != none and not measuring { number = link(back, number) }
  place(top + right, dx: -side, dy: 13mm, number)
  if data.strip.len() > 0 and not measuring {
    place(bottom + left, dx: side, dy: -5mm, strip(current))
  }
}

// Plain-text notes: paragraphs of lines.
#let notes-block(notes) = if notes.len() > 0 {
  v(10mm)
  set par(spacing: 1em)
  for lines in notes { par(text(12pt, lines.join(linebreak()))) }
}

// Reports a page span to render.py in measure mode.
#let report(id, step, with, start) = if measuring {
  context [#metadata((
    id: id,
    step: step,
    with: with,
    first: locate(start).page(),
    last: here().page(),
  )) <pages>]
}

// ---------- song page ---------- (docs/layout.md, "Song page")

// The fit (docs/layout.md, "Fitting a song on one page"; ADR-0004): each song is set
// at the first step at which it fits on one page, which render.py measures. A step
// sets the lyrics' size and spacing, and whether repeated choruses collapse.
#let small-size = 12pt
#let smallest-size = 11.5pt // never smaller
#let tight-leading = 0.485em // 15pt baseline to baseline at body-size
#let fit-steps = (
  (size: body-size, leading: body-leading, collapse: false), // 0: about 17.1pt apart
  (size: body-size, leading: tight-leading, collapse: false), // 1: 15pt
  (size: small-size, leading: tight-leading, collapse: false), // 2: about 13.8pt
  (size: small-size, leading: tight-leading, collapse: true), // 3: and chorus collapse
  (size: smallest-size, leading: tight-leading, collapse: true), // 4: about 13.3pt
)

// The title line: the title at 22pt, then the artist or "(continued)" at half its
// size. The header has room for one line only, so an artist that doesn't fit moves
// to the credit line; a title too long by itself, or with "(continued)", shrinks to
// fit. Needs context.
#let title-w = page-w - 2 * side - 16mm
#let title-rest(size, rest) = { h(2.5mm); box(text(size / 2, fill: muted, rest)) }
#let title-size(title, rest) = {
  let line = text(22pt, weight: "bold", title) + if rest != none { title-rest(22pt, rest) }
  calc.min(22pt, 22pt * 0.98 * (title-w / measure(line).width)) // 2% spare, so no wrap
}
#let artist-on-title-line(song) = song.artist != "" and title-size(song.title, song.artist) >= 22pt

#let song-page(song, show-diagrams, step, variant) = {
  let fit = fit-steps.at(step)
  let key = song.id + variant
  let start = label("song-" + key)
  let end = label("end-" + key)
  let back = if data.type == "set-list" { <running-order> } else if data.index_page {
    label("index-" + song.id)
  }
  let cols = song.diagram_columns
  let dw = if show-diagrams and cols > 0 { cols * diagram-w + (cols - 1) * 2mm + 7mm } else { 0mm }
  // Lyrics run down to just above the "Continues" line, which stays where it was.
  let bottom = bottom-m - 10pt
  page(
    margin: (left: side, right: side + dw, top: top-m, bottom: bottom),
    header-ascent: 5.5mm,
    footer-descent: 0.3 * bottom-m - 10pt,
    // Title and artist share a baseline; continuation pages say "(continued)" instead.
    header: context {
      let first = here().page() == locate(start).page()
      let rest = if not first [(continued)] else if artist-on-title-line(song) { song.artist }
      let size = title-size(song.title, rest)
      let title = text(size, weight: "bold", song.title)
      block(width: title-w, {
        if measuring or back == none { title } else { link(back, title) }
        if rest != none { title-rest(size, rest) }
      })
    },
    footer: context {
      if here().page() < locate(end).page() {
        text(11pt, weight: "bold", fill: red)[Continues on page #(here().page() + 1) →]
      }
    },
    foreground: page-furniture(song.key, back: back),
    // Drawn as the background, so the diagrams repeat on continuation pages.
    background: if dw > 0mm {
      place(top + right, dx: -side, dy: top-m + 1mm, box(
        width: dw - 3mm,
        stroke: (left: 0.5pt + rule),
        inset: (left: 4mm),
        diagram-column(song, cols),
      ))
    },
  )[
    #heading(level: 1, bookmarked: not measuring, song.title) #start
    #context {
      // An artist with no room on the title line leads the credit line instead.
      let artist = if not artist-on-title-line(song) { song.artist } else { "" }
      if song.credit != "" or artist != "" {
        // Links to the song's entry in Credits.
        let credit = text(9pt, fill: muted, song.credit)
        if data.credits and not measuring and song.credit != "" {
          credit = link(label("credit-" + song.id), credit)
        }
        let sep = if artist != "" and song.credit != "" [ · ]
        // Tucked up under the title line, which sits in the header.
        v(-3mm)
        block(above: 0pt, text(9pt, fill: muted, artist + sep) + credit)
      }
    }
    #set text(fit.size)
    #set par(..line-gaps(fit.leading))
    #for b in song.blocks { verse(b, fit.collapse) }
    #metadata(none) #end
    #report(song.id, step, show-diagrams, start)
  ]
}

// ---------- index ---------- (docs/layout.md, "Index")

#let index-number(target) = text(fill: muted, context counter(page).at(target).first())

// The whole row, padding included, is the tap target. (The running order's rows.)
#let index-row(body, number, target, pad: 2.6mm) = {
  let row = block(
    width: 100%,
    inset: (y: pad),
    stroke: (bottom: 0.5pt + rule),
    grid(columns: (1fr, auto), column-gutter: 3mm, body, number),
  )
  link(target, row)
}

// The index: one row per song, `index-row-h` apart. Rows never wrap, so a page holds a
// known number of them, and the pages are laid out by count: one column when every
// song fits on the first page, otherwise two, balanced on the last page. Two columns
// add each letter in a gutter beside its first song.
#let index-row-h = 18pt
#let index-head-h = 14mm
#let index-top = 16mm
#let index-gap = 8mm
#let letter-w = 5mm
#let number-w = 9mm
// Every page keeps the heading's room, clear of the page number.
#let index-rows = int(calc.floor((297mm - index-top - bottom-m - index-head-h) / index-row-h))

// `s` set by `style`, cut short with an ellipsis to fit `w`. Needs context.
#let shorten(s, style, w) = {
  if measure(style(s)).width <= w { return style(s) }
  let cs = s.clusters()
  let head(n) = if n == 0 { "" } else { cs.slice(0, n).join().trim() }
  let (lo, hi) = (0, cs.len())
  while lo < hi {
    let mid = calc.ceil((lo + hi) / 2)
    if measure(style(head(mid) + "…")).width <= w { lo = mid } else { hi = mid - 1 }
  }
  style(head(lo) + "…")
}

// `gutter` is the letters' width: 0mm in a one-column index, which has none.
#let index-entry(song, letter, w, gutter) = {
  let target = label("song-" + song.id)
  let room = w - gutter - number-w
  let title(s) = text(12pt, s)
  let artist(s) = text(9.5pt, fill: muted, s)
  // The artist always keeps up to 20mm, so songs that share a title can be told
  // apart; the title gets the rest. Either is cut short with an ellipsis.
  let names = context if song.artist == "" { shorten(song.title, title, room) } else {
    let aw = calc.min(measure(artist(song.artist)).width, 20mm)
    let tw = calc.min(measure(title(song.title)).width, room - 1.5mm - aw)
    shorten(song.title, title, tw)
    h(1.5mm)
    shorten(song.artist, artist, room - tw - 1.5mm)
  }
  let mark = if letter != none { text(10pt, weight: "bold", fill: red, letter) }
  let row = block(width: w, height: index-row-h, align(horizon, {
    if gutter > 0mm { box(width: gutter, mark) }
    names
    h(1fr)
    index-number(target)
  }))
  [#link(target, row) #label("index-" + song.id)]
}

#let index-page() = {
  let n = data.index.len()
  let rows = index-rows
  let cols = if n <= rows { 1 } else { 2 }
  let full = page-w - 2 * side
  let w = if cols == 1 { full } else { (full - index-gap) / 2 }
  // Letters help find a place in a long index; a one-page index needs none.
  let gutter = if cols == 2 { letter-w } else { 0mm }
  let previous = none
  let entries = ()
  for song in data.index {
    entries.push(index-entry(song, if song.letter != previous { song.letter }, w, gutter))
    previous = song.letter
  }
  let (i, first) = (0, true)
  while i < n {
    let take = calc.min(cols * rows, n - i)
    let left = if cols == 1 or take == 2 * rows { calc.min(rows, take) } else { calc.ceil(take / 2) }
    page(margin: (x: side, top: index-top, bottom: bottom-m), foreground: page-furniture("index"))[
      #block(height: index-head-h, below: 0pt, if first [
        #heading(level: 1)[Index] <index>
        #text(22pt, weight: "bold")[Index]
      ])
      #grid(
        columns: (w,) * cols,
        column-gutter: index-gap,
        stack(..entries.slice(i, i + left)),
        ..if cols == 2 { (stack(..entries.slice(i + left, i + take)),) },
      )
    ]
    i += take
    first = false
  }
}

// ---------- set lists ----------

// Each set's name and running time, then its songs, each row a link to the song.
#let running-order-page() = page(
  margin: (x: side, top: 16mm, bottom: bottom-m),
  foreground: page-furniture("running-order"),
)[
  #heading(level: 1)[Running order] <running-order>
  #kicker[RUNNING ORDER] \
  #text(26pt, weight: "bold", data.title) \
  #text(10pt, fill: muted, data.count)
  #v(2mm)
  #for s in data.sections {
    if s.name != "" {
      block(above: 5mm, below: 1mm, {
        text(12pt, weight: "bold", fill: red, s.name)
        if s.running_time != "" { h(2mm); text(10pt, fill: muted, s.running_time) }
      })
    }
    for song in s.songs {
      let target = label("song-" + song.id)
      index-row(
        [#song.title #h(1.5mm) #text(10pt, fill: muted, song.artist)],
        index-number(target),
        target,
        pad: 1.8mm,
      )
    }
  }
]

// Before a set: its name, running time and notes.
#let break-page(s) = page(
  margin: (x: side, top: 60mm, bottom: bottom-m),
  foreground: page-furniture(s.key, back: <running-order>),
)[
  #heading(level: 1, s.name) #label(s.key)
  #text(40pt, weight: "bold", s.name) \
  #if s.running_time != "" { text(14pt, fill: muted, s.running_time) }
  #notes-block(s.notes)
]

// ---------- reference ----------

// The chord shapes in each listed tuning, then (with reference-notes on) the notes in
// each chord. Each carries the strip with Reference lit; the first is the Reference
// target.
#let reference-page(body) = page(
  margin: (x: side, top: 16mm, bottom: bottom-m),
  foreground: page-furniture("ref"),
  body,
)
#let reference-head(title, sub) = [
  #kicker[REFERENCE] \
  #text(26pt, weight: "bold", title) \
  #text(10pt, fill: muted, sub)
  #v(4mm)
]

// A row per root and a column per type, in one tuning. The cells are diagrams only,
// shrunk to fit all 108 on one page: the row and column name the chord. The first
// chart opens Reference; with several, each bookmark names its tuning.
#let chart-page(chart, first, several) = reference-page[
  #let tuning = [#chart.name (#chart.letters)]
  #if first [#heading(level: 1)[Reference] <reference>]
  #let mark = heading(level: 2, if several [Chord shapes: #tuning] else [Chord shapes])
  #mark
  #reference-head([Chord shapes], tuning)
  #grid(
    columns: (12mm,) + (1fr,) * 9,
    row-gutter: 3mm,
    align: center + horizon,
    [], ..data.chart_headings.map(h => text(9pt, weight: "bold", fill: muted, h)),
    ..chart.rows.map(row => (
      align(left, text(14pt, weight: "bold", fill: muted, row.root)),
      ..row.shapes.map(frets => if frets != none { scale(85%, reflow: true, diagram(frets)) }),
    )).flatten(),
  )
]

// The same roots and types, with each type's formula: fixed data, as checked.
#let notes-page() = reference-page[
  #heading(level: 2)[Notes in each chord]
  #reference-head([Notes in each chord], [The notes in each chord, counted up from its root, which is 1])
  #let notes = data.chord_notes
  #table(
    columns: (15mm,) + (1fr,) * 9,
    inset: (x: 0.8mm, y: 2.2mm),
    stroke: (bottom: 0.5pt + rule, x: none, top: none),
    align: left + top,
    table.header(
      [], ..notes.types.map(t => text(8.5pt, weight: "bold", t.name)),
      [], ..notes.types.map(t => text(8.5pt, fill: muted, t.formula)),
    ),
    ..notes.rows.map(row => (
      text(9pt, weight: "bold", fill: muted, row.root),
      ..row.cells.map(c => [#text(8.5pt, weight: "bold", c.chord) \ #text(8.5pt, c.notes)]),
    )).flatten(),
  )
]

// ---------- title page ----------

// Everything centred: title, subtitle, image, edition line, tuning line and notes,
// with the links along the foot. docs/layout.md has a picture.
#let title-page-w = 150mm // the title's widest; longer titles break, balanced
#let image-h = 0.42 * 297mm // the image's tallest: 42% of the page's height

// The narrowest width that keeps `body` on as few lines as it takes at `max-w`, so
// the lines come out about the same length. Typst doesn't balance lines itself.
#let balanced(body, max-w) = context {
  let height(w) = measure(block(width: w, body)).height
  let tallest = height(max-w)
  let (lo, hi) = (0mm, max-w)
  for _ in range(12) {
    let mid = (lo + hi) / 2
    if height(mid) > tallest { lo = mid } else { hi = mid }
  }
  block(width: hi, body)
}

// The title page's image, from bytes render.py read, scaled to fit the text width
// and image-h, keeping its shape.
#let title-image(format) = context {
  let picture = bytes(json(bytes(sys.inputs.image)))
  let size = measure(image(picture, format: format))
  let w = calc.min(page-w - 2 * side, image-h * (size.width / size.height))
  image(picture, format: format, width: w)
}

#let title-page() = page(margin: (x: side, top: 20mm, bottom: bottom-m))[
  #heading(level: 1)[Title]
  #set align(center)
  #v(1fr)
  #balanced(text(36pt, weight: "bold", data.title), title-page-w)
  #if data.subtitle != "" { v(3mm); text(18pt, data.subtitle) }
  #if data.image != none { v(8mm); title-image(data.image) }
  #v(8mm)
  #text(14pt, fill: muted)[#data.edition · #data.count]
  // The song diagrams' tuning, only with diagrams, then any other tuning Reference
  // has a chart for. Each chart names its own tuning, so without diagrams: no line.
  // Tuning names are lower case mid-line: "standard ukulele (GCEA)".
  #if data.chord_diagrams {
    let named(t) = [#lower(t.name) (#t.letters)]
    let others = if data.reference_page {
      data.charts.filter(c => c.letters != data.tuning.letters)
    } else { () }
    linebreak()
    text(10pt, fill: muted)[Chord shapes: #lower(data.tuning.name) ukulele (#data.tuning.letters)#if others != () [,
      with #others.map(named).join[ and ] in Reference]]
  }
  #notes-block(data.notes)
  #v(2fr)
  // Each label is one unbreakable tap target, with even space each side so that
  // every row, when they wrap, is centred.
  #data.links.map(l => box(inset: (x: 4mm), link(l.url, text(12pt, fill: red, l.label)))).join(" ")
]

// ---------- credits ----------

// The song credits, then "About this book" on a page of its own. The first page
// carries the Credits bookmark; with no credited songs, that's the About page.
#let credits-section() = {
  let credited = data.songs.filter(s => s.credit != "")
  let section-page(body) = page(
    margin: (x: side, top: 16mm, bottom: bottom-m),
    foreground: page-furniture("credits"),
    body,
  )
  let opening = [#heading(level: 1)[Credits] <credits>]
  if credited.len() > 0 {
    section-page[
      #opening
      #kicker[CREDITS] \
      #text(26pt, weight: "bold")[Words and music]
      #v(2mm)
      #columns(2, gutter: 8mm, for song in credited [
        #link(label("song-" + song.id), block(breakable: false, below: 3.5mm, {
          text(11pt, weight: "bold", song.title)
          linebreak()
          text(9pt, fill: muted, song.credit)
        })) #label("credit-" + song.id)
      ])
    ]
  }
  let made = (
    ("StrumBook", "Built this book on " + data.built, "https://github.com/sam-tmts/strumbook"),
    ("Typst", "Laid out the pages", "https://typst.app"),
    ("Atkinson Hyperlegible", "Set the words, in a typeface the Braille Institute made for clear reading",
      "https://www.brailleinstitute.org/freefont/"),
  )
  // Every source, by name; only a public link is shown, never a git address.
  for s in data.sources {
    made.push((s.name, "Songs from this collection", if s.link != "" { s.link }))
  }
  let address(url) = url.trim("https://", at: start).trim("http://", at: start).trim("/", at: end)
  section-page[
    #if credited.len() == 0 { opening }
    #heading(level: 2)[About this book]
    #kicker[ABOUT THIS BOOK] \
    #text(26pt, weight: "bold")[How it was made]
    #v(4mm)
    // Rules under each row, like the running order. The address sits under the description.
    #table(
      columns: (auto, 1fr),
      inset: (left: 0mm, right: 5mm, y: 2.6mm),
      stroke: (bottom: 0.5pt + rule, x: none, top: none),
      ..made.map(((name, what, url)) => {
        let name = text(11pt, weight: "bold", name)
        if url == none {
          (name, [#text(10pt, what) \ #text(9pt, fill: muted)[No public link]])
        } else {
          (link(url, name), [#text(10pt, what) \ #link(url, text(9pt, fill: muted, address(url)))])
        }
      }).flatten()
    )
  ]
}

// ---------- the book ----------

#if measuring {
  for song in data.songs {
    let column = data.chord_diagrams and song.diagrams.len() > 0
    for step in range(fit-steps.len()) {
      for with in if column { (true, false) } else { (false,) } {
        song-page(song, with, step, "-" + str(step) + if with { "-with" } else { "-without" })
      }
    }
  }
} else {
  // Each song's step, for scripts/fit_report.py.
  pdf.attach("fit.json", bytes(data.fit), mime-type: "application/json",
    description: "The fit step StrumBook set each song at, in book order")
  if data.title_page { title-page() }
  if data.type == "set-list" { running-order-page() }
  if data.index_page { index-page() }
  for song in data.songs {
    let set-break = song.at("break", default: none)
    if set-break != none { break-page(set-break) }
    song-page(song, song.show_diagrams, song.step, "")
  }
  if data.reference_page {
    for (i, chart) in data.charts.enumerate() {
      chart-page(chart, i == 0, data.charts.len() > 1)
    }
    if data.reference_notes { notes-page() }
  }
  if data.credits { credits-section() }
}
