// NovaBank lightweight interactive UI helpers

function showToast(message) {
  let toast = document.getElementById('nova-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'nova-toast';
    toast.className = 'toast';
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.classList.add('show');
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => toast.classList.remove('show'), 2200);
}

document.addEventListener('DOMContentLoaded', () => {
  // Mobile sidebar drawer
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebar-overlay');
  const menuBtn = document.getElementById('mobile-menu-btn');

  if (menuBtn && sidebar && overlay) {
    const closeNav = () => {
      sidebar.classList.remove('open');
      overlay.classList.remove('open');
    };
    menuBtn.addEventListener('click', () => {
      sidebar.classList.toggle('open');
      overlay.classList.toggle('open');
    });
    overlay.addEventListener('click', closeNav);
  }

  // Dismiss flash messages
  document.querySelectorAll('.alert-close').forEach((btn) => {
    btn.addEventListener('click', () => {
      const alert = btn.closest('.alert');
      if (alert) alert.remove();
    });
  });

  // Copy to clipboard buttons
  document.querySelectorAll('[data-copy]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const value = btn.getAttribute('data-copy');
      try {
        await navigator.clipboard.writeText(value);
        showToast(`Copied: ${value}`);
      } catch {
        const temp = document.createElement('input');
        temp.value = value;
        document.body.appendChild(temp);
        temp.select();
        document.execCommand('copy');
        temp.remove();
        showToast(`Copied: ${value}`);
      }
    });
  });

  // Virtual card reveal/hide toggle
  document.querySelectorAll('[data-toggle-card]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const cardId = btn.getAttribute('data-toggle-card');
      const numEl = document.getElementById(`card-num-${cardId}`);
      const cvvEl = document.getElementById(`card-cvv-${cardId}`);
      if (!numEl) return;
      const revealed = btn.dataset.revealed === 'true';
      if (revealed) {
        numEl.textContent = numEl.dataset.masked;
        if (cvvEl) cvvEl.textContent = '•••';
        btn.textContent = 'Reveal Details';
        btn.dataset.revealed = 'false';
      } else {
        numEl.textContent = numEl.dataset.full;
        if (cvvEl) cvvEl.textContent = cvvEl.dataset.full;
        btn.textContent = 'Hide Details';
        btn.dataset.revealed = 'true';
      }
    });
  });

  // Demo login quick-fill button
  const demoFillBtn = document.getElementById('fill-demo-btn');
  if (demoFillBtn) {
    demoFillBtn.addEventListener('click', () => {
      const userField = document.querySelector('input[name="username"]');
      const passField = document.querySelector('input[name="password"]');
      if (userField && passField) {
        userField.value = 'demo';
        passField.value = 'DemoBank@2026';
        showToast('Demo credentials filled — click Sign In!');
      }
    });
  }

  // Transfer mode segmented tabs
  const modeInput = document.querySelector('input[name="mode"]');
  const modeTabs = document.querySelectorAll('[data-transfer-mode]');
  const internalGroup = document.getElementById('internal-dest-group');
  const externalGroup = document.getElementById('external-dest-group');

  function setTransferMode(mode) {
    if (!modeInput) return;
    modeInput.value = mode;
    modeTabs.forEach((tab) => {
      tab.classList.toggle('active', tab.dataset.transferMode === mode);
    });
    if (internalGroup) internalGroup.style.display = mode === 'internal' ? '' : 'none';
    if (externalGroup) externalGroup.style.display = mode === 'external' ? '' : 'none';
  }

  if (modeTabs.length && modeInput) {
    modeTabs.forEach((tab) => {
      tab.addEventListener('click', () => setTransferMode(tab.dataset.transferMode));
    });
    setTransferMode(modeInput.value || 'internal');
  }

  // Quick-fill recipient account number on Transfer page
  document.querySelectorAll('[data-fill-recipient]').forEach((btn) => {
    btn.addEventListener('click', () => {
      setTransferMode('external');
      const input = document.querySelector('input[name="recipient_account_number"]');
      if (input) {
        input.value = btn.dataset.fillRecipient;
        showToast(`Selected recipient ${btn.dataset.fillRecipient}`);
      }
    });
  });

  // Render Chart.js visualizations if present
  if (window.Chart) {
    const cashflowEl = document.getElementById('cashflowChart');
    if (cashflowEl) {
      const labels = JSON.parse(cashflowEl.dataset.labels || '[]');
      const income = JSON.parse(cashflowEl.dataset.income || '[]');
      const spending = JSON.parse(cashflowEl.dataset.spending || '[]');
      const currency = cashflowEl.dataset.currency || '$';

      new Chart(cashflowEl, {
        type: 'bar',
        data: {
          labels,
          datasets: [
            {
              label: 'Income',
              data: income,
              backgroundColor: 'rgba(16, 185, 129, 0.85)',
              borderRadius: 7,
              maxBarThickness: 28,
            },
            {
              label: 'Spending',
              data: spending,
              backgroundColor: 'rgba(37, 99, 235, 0.82)',
              borderRadius: 7,
              maxBarThickness: 28,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { position: 'top', align: 'end', labels: { usePointStyle: true, boxWidth: 8 } },
            tooltip: {
              callbacks: {
                label: (ctx) => `${ctx.dataset.label}: ${currency}${Number(ctx.parsed.y).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
              },
            },
          },
          scales: {
            x: { grid: { display: false } },
            y: {
              beginAtZero: true,
              grid: { color: '#eef2f7' },
              ticks: {
                callback: (val) => `${currency}${Number(val).toLocaleString()}`,
              },
            },
          },
        },
      });
    }

    const categoryEl = document.getElementById('categoryChart');
    if (categoryEl) {
      const labels = JSON.parse(categoryEl.dataset.labels || '[]');
      const values = JSON.parse(categoryEl.dataset.values || '[]');
      const currency = categoryEl.dataset.currency || '$';

      if (labels.length > 0) {
        new Chart(categoryEl, {
          type: 'doughnut',
          data: {
            labels,
            datasets: [
              {
                data: values,
                backgroundColor: [
                  '#2563eb', '#10b981', '#8b5cf6', '#f59e0b',
                  '#ec4899', '#06b6d4', '#f97316', '#64748b',
                ],
                borderWidth: 2,
                borderColor: '#ffffff',
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: '66%',
            plugins: {
              legend: { position: 'bottom', labels: { usePointStyle: true, boxWidth: 8, padding: 12 } },
              tooltip: {
                callbacks: {
                  label: (ctx) => `${ctx.label}: ${currency}${Number(ctx.parsed).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
                },
              },
            },
          },
        });
      }
    }
  }
});
