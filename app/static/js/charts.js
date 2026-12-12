// Sayfadaki <canvas data-chart="..." data-source="id"> öğelerini Chart.js ile çizer.
// Veri, <script type="application/json" id="..."> bloğundan okunur (çalıştırılabilir satır içi script yok).
(function () {
  var palette = ["#12355b", "#e07a1f", "#2a9d8f", "#c0392b", "#8e6bbf", "#6c757d", "#d4a017", "#3a86ff", "#ff6f91", "#43aa8b", "#9c6644", "#577590", "#f94144", "#90be6d"];
  var tl = function (v) { return Number(v).toLocaleString("tr-TR", { minimumFractionDigits: 0, maximumFractionDigits: 0 }) + " ₺"; };

  document.querySelectorAll("canvas[data-chart]").forEach(function (canvas) {
    var source = document.getElementById(canvas.getAttribute("data-source"));
    if (!source) { return; }
    var data = JSON.parse(source.textContent);
    var type = canvas.getAttribute("data-chart");
    var round = type === "doughnut";
    data.datasets.forEach(function (ds, i) {
      var color = ds.color || palette[i % palette.length];
      if (round) {
        ds.backgroundColor = data.labels.map(function (_, j) { return palette[j % palette.length]; });
      } else {
        ds.backgroundColor = color;
        ds.borderColor = color;
        ds.tension = 0.25;
      }
    });
    new Chart(canvas, {
      type: type,
      data: data,
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: round ? "right" : "bottom" },
          tooltip: { callbacks: { label: function (ctx) { return (ctx.dataset.label || ctx.label) + ": " + tl(ctx.parsed.y !== undefined ? ctx.parsed.y : ctx.parsed); } } }
        },
        scales: round ? {} : { y: { beginAtZero: true, ticks: { callback: tl } } }
      }
    });
  });
})();
