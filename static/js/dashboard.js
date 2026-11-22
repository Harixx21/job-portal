document.addEventListener('DOMContentLoaded', () => {
  const parseData = (elementId, fallback) => {
    try {
      const element = document.getElementById(elementId);
      return JSON.parse(element?.textContent || fallback || '[]');
    } catch (error) {
      return [];
    }
  };
  const statusCanvas = document.getElementById('statusChart');
  if (statusCanvas && window.Chart) {
    const data = parseData('statusChartData', statusCanvas.dataset.status);
    new Chart(statusCanvas, {
      type: 'doughnut',
      data: { labels: data.map((x) => x.label || x.status), datasets: [{ data: data.map((x) => x.total), backgroundColor: ['#0d6efd', '#198754', '#ffc107', '#dc3545', '#20c997'] }] },
      options: { maintainAspectRatio: false }
    });
  }
  const usersCanvas = document.getElementById('usersChart');
  if (usersCanvas && window.Chart) {
    const data = parseData('usersChartData', usersCanvas.dataset.users);
    new Chart(usersCanvas, {
      type: 'bar',
      data: { labels: data.map((x) => x.month), datasets: [{ label: usersCanvas.dataset.label || 'Users', data: data.map((x) => x.total), backgroundColor: '#0d6efd' }] },
      options: { maintainAspectRatio: false, scales: { y: { beginAtZero: true } } }
    });
  }
  const registrationsCanvas = document.getElementById('registrationsChart');
  if (registrationsCanvas && window.Chart) {
    const data = parseData('registrationsChartData');
    new Chart(registrationsCanvas, {
      type: 'bar',
      data: { labels: data.map((x) => x.month), datasets: [{ label: 'Users', data: data.map((x) => x.total), backgroundColor: '#198754' }] },
      options: { maintainAspectRatio: false, scales: { y: { beginAtZero: true } } }
    });
  }
});
