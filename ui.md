# Pages and charts

For any web app that shows data to people: nothing here names a project.
What a project's pages show, and its own components, are in its docs.

- **Draw a chart instead of a list of numbers** for any figure compared
  with others. Use the chart that fits:
  - shares as bars;
  - gaps with their noise as dot-and-whisker charts;
  - A against B as a grid;
  - change over time as sparklines.

  Keep the exact number one tap away. A number that isn't compared stays
  text. Keep charts accurate: no bands or tiers the data doesn't support.
- **Read through pictures and marks, not sentences.** Start a page from
  sprites or icons, marks and colour; keep words for the hover or tap
  box. Cut any fact shown twice, and make "what to focus on" obvious.
  Prose rows "read like a log" and hide the comparison the page exists
  for. Show mock-ups before building.
- **A "tier list" is banded rows**: a row per grade (S, A, B, C, D, ...)
  with every entity of that grade listed together in it, as pills or
  sprites. Not a sortable table with a grade column; that is a ranking
  or leaderboard, and the two terms are not interchangeable.
- **Make every orderable list or chart sortable by the viewer**, by every
  figure that makes sense:
  - Column headers and the labels above chart parts are clickable. A
    second click reverses, with an arrow showing the order.
  - Card grids get one row of tappable sort words. Never a dropdown.
  - Give it a sensible default, and keep the choice in the URL so links
    share it.
  - A row keeps its colour whatever the order.
- **Every note earns its place.** For each caption or muted paragraph, ask
  what the reader couldn't work out without it.
  - Units and scopes go into the heading or column label.
  - Method explanations go behind a tap or into the docs.
  - Keep only what changes how a figure is read.
- **Use one shared kit.** Pages compose one set of shared components.
  - Anything a page adds that another could use goes back into the kit.
  - Fix a shared pattern in the kit, so every page gets the fix.
- **Overlapping categories get one multi-select filter.** When a filter's
  values can hold together (an item fits several categories), use one
  control that:
  - takes several values;
  - returns what matches every one of them;
  - offers the full real list of values.

  Never split it into a "primary" and an "additional" control.
- **Fit a phone (390 px) by condensing**: shorter headers, image-only
  cells, fewer decimals, secondary columns folded into a compact line
  under the name. A sideways-scrolling wrapper isn't a fix; nothing
  scrolls inside a panel.
- **The owner sees a page change running before any push or PR.** Serve
  it locally on loopback (the dev server, or a rendered draft) and show
  the owner the pages to look at, with screenshots in the store; push
  only after their OK. A page is judged by looking at it, and a pull
  request is too late to find that it reads wrong.
