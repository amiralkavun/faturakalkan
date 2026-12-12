// FaturaKalkan ortak betikleri (CSP: satır içi script yok, hepsi burada)
document.addEventListener("submit", function (event) {
  var button = event.submitter;
  var message = button && button.getAttribute("data-confirm");
  if (message && !window.confirm(message)) {
    event.preventDefault();
  }
});
