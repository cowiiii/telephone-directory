import { NavLink, Route, Routes } from "react-router";
import { ContactsPage } from "./ContactsPage";
import { REPORT_URL, useApi } from "./api";
import type { Report } from "./api";

// вход: нет
// выход: страница статистики по группам
// назначение: показать актуальный отчёт и его состояния загрузки, ошибки и пустого результата
function ReportsPage() {
  const report = useApi<Report>(REPORT_URL);

  return (
    <main id="main-content" className="report-page">
      <div className="page-heading">
        <div><h1>Статистика по группам</h1></div>
        <button type="button" className="button secondary" onClick={report.reload} disabled={report.loading}>
          <span aria-hidden="true">↻</span> Обновить
        </button>
      </div>
      {report.loading && <p role="status" className="status-panel muted">Загрузка отчёта…</p>}
      {report.error && <p role="alert" className="error-box">{report.error}</p>}
      {report.data && (
        <>
          <div className="report-total">
            <span>Всего контактов</span>
            <strong>{report.data.total_contacts}</strong>
          </div>
          {report.data.groups.length === 0 ? (
            <p className="status-panel muted">Групп пока нет.</p>
          ) : (
            <div className="report-table">
              <table>
                <thead><tr><th scope="col">Группа</th><th scope="col">Контакты</th></tr></thead>
                <tbody>
                  {report.data.groups.map(
                    // вход: group — имя группы и подсчитанное число записей
                    // выход: строка таблицы статистики
                    // назначение: показать количество контактов, включая нулевые значения
                    (group) => <tr key={group.group_id}><th scope="row">{group.group_name}</th><td>{group.contact_count}</td></tr>,
                  )}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </main>
  );
}

// вход: нет
// выход: разметка приложения с навигацией и текущей страницей
// назначение: открыть контакты или отчёты по адресу браузера
export function App() {
  return (
    <>
      <a className="skip-link" href="#main-content">Перейти к содержимому</a>
      <header className="topbar">
        <div className="topbar-inner">
          <NavLink to="/" end className="brand">
            <span className="brand-icon book-icon" aria-hidden="true" />
            <span>Телефонный справочник</span>
          </NavLink>
          <nav aria-label="Основная навигация" className="top-nav">
            <NavLink to="/" end>Контакты</NavLink>
            <NavLink to="/reports">Отчёты</NavLink>
          </nav>
        </div>
      </header>
      <Routes>
        <Route path="/" element={<ContactsPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="*" element={<main id="main-content" className="report-page"><h1>Страница не найдена</h1><NavLink to="/">К контактам</NavLink></main>} />
      </Routes>
    </>
  );
}
