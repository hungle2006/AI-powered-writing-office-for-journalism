// Preserve old shared links such as /#writing after the public homepage
// becomes Start. Plain visits and the Start page's own anchors never redirect.
if (['#dashboard', '#office', '#writing'].includes(location.hash)) {
  location.replace('./index.html' + location.hash);
}
