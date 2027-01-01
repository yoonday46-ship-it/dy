// build.py가 report.json 내용을 읽어 호출한다. 글자 크기는 --input size로 받는다.
#let d = json("data.json")
#let size = float(sys.inputs.at("size", default: "10")) * 1pt
#let ink = rgb("#111827")
#let navy = rgb("#163a63")
#let pale = rgb("#f1f6fb")
#let rule = rgb("#b9cbdd")
#set document(title: d.title)
#set page(paper: "a4", margin: (x: 13mm, top: 12mm, bottom: 13mm), footer: context [
  #set text(7.5pt, fill: ink)
  #d.title #h(1fr) #counter(page).display("1 / 1", both: true)
])
#set text(font: "Hahmlet", size: size, lang: "ko", fill: ink, weight: 450)
#set par(leading: 0.62em, spacing: 0.75em, justify: false)
// 단어 중간에서 줄이 끊기지 않도록 어절마다 묶고, [1]은 출처로 가는 링크로 바꾼다.
#let rich(s) = s.replace(regex(" +(\[\d+\])"), m => m.captures.at(0)).split(" ").map(w => {
  let m = w.matches(regex("\[(\d+)\]"))
  if m.len() == 0 { if w.clusters().len() <= 16 { box(w) } else { w } } else {
    let at = 0
    box(for x in m {
      w.slice(at, x.start)
      link(label("s" + x.captures.at(0)), super(typographic: false, size: 0.68em, text(fill: navy, weight: 700, x.text)))
      at = x.end
    } + w.slice(at))
  }
}).join(" ")
#let refs(b) = b.source.map(i => "[" + str(i) + "]").join("")
#let cap(b) = text(0.92em, weight: 700, fill: navy, rich(b.title))
#let src(b) = if b.source.len() > 0 { text(0.78em, rich("출처 " + refs(b))) }
// 최소 간격을 지키면서 남는 공간을 고르게 나눠 쪽을 채운다.
#let gap(w) = { v(0.9em); v(w) }

#let show-block(b) = block(breakable: false, width: 100%, {
  if b.type == "text" { rich(b.text) } else if b.type == "chart" {
    cap(b); linebreak(); image(b.svg, width: 100%); src(b)
  } else if b.type == "table" {
    cap(b)
    table(columns: b.head.len(), stroke: (x, y) => (bottom: 0.5pt + rule, top: if y == 0 { 1pt + navy }),
      fill: (x, y) => if y == 0 { pale }, inset: (x: 0.5em, y: 0.42em),
      table.header(..b.head.map(c => text(0.88em, weight: 700, rich(c)))),
      ..b.rows.flatten().map(c => text(0.88em, rich(c))))
    src(b)
  } else if b.type == "image" {
    cap(b); linebreak(); layout(area => {
      let tall = measure(image(b.copy, width: area.width)).height > 60mm
      if tall { image(b.copy, height: 60mm) } else { image(b.copy, width: 100%) }
    })
    if b.at("ai", default: false) { text(0.78em)[AI로 만든 그림] } else { src(b) }
  } else if b.type == "video" {
    cap(b); linebreak()
    text(0.85em, link(b.url, b.url) + if b.at("time", default: "") != "" { [ (#b.time 부터)] }); linebreak(); src(b)
  }
})

#block(width: 100%, fill: pale, inset: (x: 5mm, y: 4mm), stroke: (bottom: 1.5pt + navy), {
  text(1.95em, weight: 800, fill: navy, rich(d.title))
  if d.at("subtitle", default: "") != "" { linebreak(); text(1.05em, weight: 500, rich(d.subtitle)) }
  linebreak(); text(0.85em)[조사 일자 #d.date]
})
#gap(1fr)
#block(width: 100%, {
  text(1.15em, weight: 800, fill: navy)[핵심 결론]
  list(marker: text(fill: navy)[•], ..d.summary.map(rich))
})
#for (i, q) in d.questions.enumerate() {
  gap(1fr)
  let txt = q.blocks.filter(b => b.type in ("text", "video"))
  let fig = q.blocks.filter(b => b.type not in ("text", "video"))
  block(breakable: false, width: 100%, {
    block(width: 100%, stroke: (bottom: 0.7pt + rule), inset: (bottom: 0.35em),
      text(1.15em, weight: 800, fill: navy, [#(i + 1). ] + rich(q.q)))
    if fig.len() == 0 { txt.map(show-block).join() }
    else if fig.len() == 1 { grid(columns: (1fr, 1fr), column-gutter: 6mm, txt.map(show-block).join(), show-block(fig.at(0))) }
    else {
      txt.map(show-block).join()
      grid(columns: (1fr, 1fr), column-gutter: 6mm, row-gutter: 3mm, ..fig.map(show-block))
    }
  })
}
#gap(1fr)
#block(breakable: false, width: 100%, {
  text(1.15em, weight: 800, fill: navy)[교차 확인]
  table(columns: (1fr, auto, 1fr), stroke: (x, y) => (bottom: 0.5pt + rule, top: if y == 0 { 1pt + navy }),
    fill: (x, y) => if y == 0 { pale }, inset: (x: 0.5em, y: 0.42em),
    table.header(..("확인한 내용", "결과", "근거").map(c => text(0.88em, weight: 700, c))),
    ..d.checks.map(c => (text(0.88em, rich(c.claim)), text(0.88em, weight: 700, rich(c.result)),
      text(0.88em, rich(c.at("note", default: "") + " " + refs(c))))).flatten())
})
#if d.unverified.len() > 0 {
  gap(1fr)
  block(breakable: false, width: 100%, {
    text(1.15em, weight: 800, fill: navy)[확인하지 못한 것]
    list(marker: text(fill: navy)[•], ..d.unverified.map(rich))
  })
}
#gap(1fr)
#block(width: 100%, {
  text(1.15em, weight: 800, fill: navy)[출처]
  set text(0.8em)
  for s in d.sources {
    block(spacing: 0.55em)[#metadata(s.id) #label("s" + str(s.id))#strong[[#s.id]] #rich(s.publisher + ", " + s.title + " (" + s.date + ", " + s.kind + if s.opened { ")" } else { ", 원문 미열람)" }) #link(s.url, s.url)]
  }
})
