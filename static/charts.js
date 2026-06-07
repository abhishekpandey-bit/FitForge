// ─────────────────────────────────────────────────────────────────────────────
// FitForge — charts.js
// All Chart.js chart builders for the /stats page.
// ─────────────────────────────────────────────────────────────────────────────

// ── Shared defaults ───────────────────────────────────────────────────────
const ACCENT  = '#f97316';
const GREEN   = '#22c55e';
const PURPLE  = '#a855f7';
const BLUE    = '#3b82f6';
const YELLOW  = '#eab308';
const RED     = '#ef4444';

const GRID_COLOR   = 'rgba(255,255,255,0.05)';
const TEXT_COLOR   = '#7a8099';

Chart.defaults.color           = TEXT_COLOR;
Chart.defaults.borderColor     = GRID_COLOR;
Chart.defaults.font.family     = 'DM Sans, system-ui, sans-serif';
Chart.defaults.font.size       = 12;

// Pie/Doughnut colours pool
const PIE_COLORS = [ACCENT, GREEN, PURPLE, BLUE, YELLOW, RED,
                    '#06b6d4', '#84cc16', '#f43f5e', '#8b5cf6'];

// Shared tooltip style
const TOOLTIP = {
  backgroundColor: '#1a1e28',
  borderColor: '#2a2f3e',
  borderWidth: 1,
  titleColor: '#e8eaf0',
  bodyColor: '#7a8099',
  padding: 12,
  cornerRadius: 10,
};

// Track chart instances so we can destroy & rebuild
let progressionChart = null;
let volumeChart      = null;
let muscleChart      = null;
let freqChart        = null;

// ─────────────────────────────────────────────────────────────────────────────
// 1. WEIGHT PROGRESSION (line chart) — updates when exercise is selected
// ─────────────────────────────────────────────────────────────────────────────
function buildProgressionChart(data) {
  const ctx = document.getElementById('progressionChart');
  if (!ctx) return;

  if (progressionChart) progressionChart.destroy();

  if (!data || data.length === 0) {
    ctx.getContext('2d').clearRect(0, 0, ctx.width, ctx.height);
    return;
  }

  const labels  = data.map(d => d.date   ?? d.workout_date);
  const weights = data.map(d => d.weight ?? d.max_weight);

  progressionChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [{
        label: 'Max Weight (kg)',
        data: weights,
        borderColor: ACCENT,
        backgroundColor: 'rgba(249,115,22,0.12)',
        pointBackgroundColor: ACCENT,
        pointRadius: 5,
        pointHoverRadius: 7,
        fill: true,
        tension: 0.35,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { ...TOOLTIP, callbacks: {
          label: ctx => ` ${ctx.parsed.y} kg`
        }}
      },
      scales: {
        x: { grid: { color: GRID_COLOR }, ticks: { color: TEXT_COLOR } },
        y: {
          grid: { color: GRID_COLOR },
          ticks: { color: TEXT_COLOR, callback: v => v + ' kg' }
        }
      }
    }
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// 2. WEEKLY VOLUME (bar chart)
// ─────────────────────────────────────────────────────────────────────────────
function buildVolumeChart(data) {
  const ctx = document.getElementById('volumeChart');
  if (!ctx || !data) return;
  if (volumeChart) volumeChart.destroy();

  const labels  = data.map(d => d.week);
  const volumes = data.map(d => Math.round(d.volume));

  volumeChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label: 'Volume (kg)',
        data: volumes,
        backgroundColor: 'rgba(249,115,22,0.7)',
        hoverBackgroundColor: ACCENT,
        borderRadius: 6,
        borderSkipped: false,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { ...TOOLTIP, callbacks: {
          label: ctx => ` ${ctx.parsed.y.toLocaleString()} kg`
        }}
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: TEXT_COLOR } },
        y: {
          grid: { color: GRID_COLOR },
          ticks: { color: TEXT_COLOR, callback: v => v.toLocaleString() + ' kg' }
        }
      }
    }
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// 3. MUSCLE GROUP DISTRIBUTION (doughnut chart)
// ─────────────────────────────────────────────────────────────────────────────
function buildMuscleChart(data) {
  const ctx = document.getElementById('muscleChart');
  if (!ctx || !data) return;
  if (muscleChart) muscleChart.destroy();

  const labels = data.map(d => d.muscle_group);
  const values = data.map(d => d.total_sets);

  muscleChart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: PIE_COLORS.slice(0, labels.length),
        hoverOffset: 8,
        borderWidth: 2,
        borderColor: '#13161e',
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '62%',
      plugins: {
        legend: {
          position: 'right',
          labels: {
            color: TEXT_COLOR,
            padding: 14,
            boxWidth: 12,
            boxHeight: 12,
            usePointStyle: true,
          }
        },
        tooltip: { ...TOOLTIP, callbacks: {
          label: ctx => ` ${ctx.label}: ${ctx.parsed} sets`
        }}
      }
    }
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// 4. WORKOUT FREQUENCY (bar chart)
// ─────────────────────────────────────────────────────────────────────────────
function buildFreqChart(data) {
  const ctx = document.getElementById('freqChart');
  if (!ctx || !data) return;
  if (freqChart) freqChart.destroy();

  const labels = data.map(d => d.week);
  const counts = data.map(d => d.count);

  freqChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label: 'Workouts',
        data: counts,
        backgroundColor: 'rgba(34,197,94,0.65)',
        hoverBackgroundColor: GREEN,
        borderRadius: 6,
        borderSkipped: false,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { ...TOOLTIP }
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: TEXT_COLOR } },
        y: {
          grid: { color: GRID_COLOR },
          ticks: { color: TEXT_COLOR, stepSize: 1 },
          min: 0,
        }
      }
    }
  });
}
