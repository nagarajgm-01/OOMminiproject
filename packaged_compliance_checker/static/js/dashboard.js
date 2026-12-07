document.addEventListener("DOMContentLoaded", () => {
  const search = document.getElementById("historySearch");
  const table = document.getElementById("historyTable");
  const filterButtons = document.querySelectorAll(".filter-btn");
  let activeFilter = "all";

  function filterRows() {
    if (!table) return;
    const term = search ? search.value.trim().toLowerCase() : "";
    table.querySelectorAll("tbody tr").forEach(row => {
      const matchesName = row.dataset.name.includes(term);
      const matchesStatus = activeFilter === "all" || row.dataset.status === activeFilter;
      row.hidden = !(matchesName && matchesStatus);
    });
  }
  if (search) search.addEventListener("input", filterRows);
  filterButtons.forEach(button => button.addEventListener("click", () => {
    filterButtons.forEach(item => item.classList.remove("active"));
    button.classList.add("active");
    activeFilter = button.dataset.filter;
    filterRows();
  }));
});
