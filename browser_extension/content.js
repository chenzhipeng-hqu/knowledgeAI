// browser_extension/content.js
chrome.runtime.onMessage.addListener(function (request, sender, sendResponse) {
  if (request.action !== 'extract') return

  try {
    const doc = document.cloneNode(true)
    const reader = new Readability(doc)
    const article = reader.parse()

    if (article) {
      sendResponse({ title: article.title, content: article.textContent })
    } else {
      sendResponse({ title: document.title, content: document.body.innerText })
    }
  } catch (e) {
    sendResponse({ title: document.title, content: document.body.innerText })
  }

  return true
})
