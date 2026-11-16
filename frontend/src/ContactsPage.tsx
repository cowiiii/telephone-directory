import { useEffect, useState } from "react";
import type { ChangeEvent } from "react";
import { GROUPS_URL, PAGE_SIZE, contactPageUrl, useApi } from "./api";
import type { Contact, ContactPage, Filters, Group, GroupList } from "./api";
import { ContactForm, DeleteDialog, GroupForm } from "./Forms";

type Overlay =
  | { kind: "contact"; contact?: Contact }
  | { kind: "group"; group?: Group }
  | { kind: "deleteContact"; contact: Contact }
  | { kind: "deleteGroup"; group: Group };

type GroupSidebarProps = {
  groups: Group[];
  selected: number | null;
  onSelect: (groupId: number | null) => void;
  onOpen: (overlay: Overlay) => void;
};

// вход: props — группы, выбранный фильтр и действия с группами
// выход: боковая панель групп
// назначение: предоставить фильтрацию и управление группами
function GroupSidebar({ groups, selected, onSelect, onOpen }: GroupSidebarProps) {
  // вход: нет
  // выход: нет
  // назначение: снять фильтр группы
  function selectAll() {
    onSelect(null);
  }

  // вход: нет
  // выход: нет
  // назначение: открыть форму создания группы
  function createGroup() {
    onOpen({ kind: "group" });
  }

  return (
    <aside className="groups-panel" aria-labelledby="groups-heading">
      <h2 id="groups-heading">Группы</h2>
      <div className="group-options">
        <button type="button" className="group-select" aria-pressed={selected === null} onClick={selectAll}>
          <span className="group-mark all-mark" aria-hidden="true" /> Все контакты
        </button>
        {groups.map(
          // вход: group — группа справочника
          // выход: строка фильтра с кнопками действий
          // назначение: отобразить отдельную группу в боковой панели
          function renderGroup(group) {
            // вход: нет
            // выход: нет
            // назначение: показать контакты текущей группы
            function selectGroup() {
              onSelect(group.id);
            }
            // вход: нет
            // выход: нет
            // назначение: открыть форму переименования текущей группы
            function editGroup() {
              onOpen({ kind: "group", group });
            }
            // вход: нет
            // выход: нет
            // назначение: запросить подтверждение удаления текущей группы
            function deleteGroup() {
              onOpen({ kind: "deleteGroup", group });
            }

            return (
              <div key={group.id} className="group-option">
                <button type="button" className="group-select" onClick={selectGroup} aria-pressed={selected === group.id}>
                  <span className="group-mark" aria-hidden="true" /> {group.name}
                </button>
                <button type="button" className="icon-button" aria-label={"Переименовать группу " + group.name} title="Переименовать" onClick={editGroup}>
                  <span aria-hidden="true">✎</span>
                </button>
                <button type="button" className="icon-button danger-text" aria-label={"Удалить группу " + group.name} title="Удалить" onClick={deleteGroup}>
                  <span aria-hidden="true">×</span>
                </button>
              </div>
            );
          },
        )}
      </div>
      <button type="button" className="button secondary group-add" onClick={createGroup}>
        <span aria-hidden="true">＋</span> Создать группу
      </button>
    </aside>
  );
}

type ContactListProps = {
  page: ContactPage;
  groups: Group[];
  pageCount: number;
  onPage: (page: number) => void;
  onOpen: (overlay: Overlay) => void;
};

// вход: props — страница контактов, группы, число страниц и обработчики действий
// выход: список записей и пагинация
// назначение: показать сохранённые контакты и дать доступ к редактированию
function ContactList({ page, groups, pageCount, onPage, onOpen }: ContactListProps) {
  const groupNames = new Map<number, string>();
  for (const group of groups) groupNames.set(group.id, group.name);

  // вход: нет
  // выход: нет
  // назначение: запросить предыдущую страницу
  function previousPage() {
    onPage(page.page - 1);
  }

  // вход: нет
  // выход: нет
  // назначение: запросить следующую страницу
  function nextPage() {
    onPage(page.page + 1);
  }

  return (
    <>
      <div className="contact-list">
        <div className="contact-columns contact-head" aria-hidden="true">
          <span>Имя</span><span>Телефон</span><span>Email</span><span>Группа</span><span>Действия</span>
        </div>
        <ul aria-label="Список контактов">
          {page.items.map(
            // вход: contact — запись справочника
            // выход: строка контакта с действиями
            // назначение: показать данные записи и открыть её формы
            function renderContact(contact) {
              // вход: нет
              // выход: нет
              // назначение: открыть поля и примечание контакта для просмотра или изменения
              function editContact() {
                onOpen({ kind: "contact", contact });
              }
              // вход: нет
              // выход: нет
              // назначение: запросить подтверждение удаления контакта
              function deleteContact() {
                onOpen({ kind: "deleteContact", contact });
              }

              return (
                <li key={contact.id} className="contact-columns contact-row">
                  <strong>{contact.name}</strong>
                  <span className="contact-phone">{contact.phone}</span>
                  <span className="contact-email">{contact.email}</span>
                  <span className="group-pill">{groupNames.get(contact.group_id) ?? "Группа №" + contact.group_id}</span>
                  <div className="contact-actions">
                    <button type="button" className="row-action" onClick={editContact} aria-label={"Редактировать контакт " + contact.name}>Редактировать</button>
                    <button type="button" className="row-action danger-text" onClick={deleteContact} aria-label={"Удалить контакт " + contact.name}>Удалить</button>
                  </div>
                </li>
              );
            },
          )}
        </ul>
      </div>
      {pageCount > 1 && (
        <nav className="pagination" aria-label="Страницы контактов">
          <button type="button" onClick={previousPage} className="button secondary" disabled={page.page <= 1}>← Назад</button>
          <span>Страница {page.page} из {pageCount}</span>
          <button type="button" onClick={nextPage} className="button secondary" disabled={page.page >= pageCount}>Далее →</button>
        </nav>
      )}
    </>
  );
}

const INITIAL_FILTERS: Filters = { search: "", groupId: null, page: 1 };

// вход: нет
// выход: страница контактов
// назначение: объединить рабочие формы, фильтры, списки и сообщения справочника
export function ContactsPage() {
  const [filters, setFilters] = useState(INITIAL_FILTERS);
  const [searchInput, setSearchInput] = useState("");
  const [overlay, setOverlay] = useState<Overlay | null>(null);
  const [notice, setNotice] = useState("");
  const groups = useApi<GroupList>(GROUPS_URL);
  const contacts = useApi<ContactPage>(contactPageUrl(filters));
  const groupItems = groups.data?.items ?? [];
  const pageCount = Math.max(1, Math.ceil((contacts.data?.total ?? 0) / PAGE_SIZE));
  const outOfRange = contacts.data !== null && filters.page > pageCount;
  const waitingForSearch = searchInput.trim() !== filters.search;

  // вход: нет
  // выход: функция очистки таймера или нет при неизменном запросе
  // назначение: сбросить страницу и начать поиск после паузы во вводе
  useEffect(function debounceSearch() {
    if (!waitingForSearch) return;
    // вход: нет
    // выход: нет
    // назначение: применить поисковую строку, сохранив актуальную группу
    function applySearch() {
      // вход: current — действующий фильтр
      // выход: фильтр с новым запросом и первой страницей
      // назначение: применить поиск к выбранной группе
      setFilters(function updateSearch(current) {
        return { ...current, search: searchInput.trim(), page: 1 };
      });
    }
    const timer = window.setTimeout(applySearch, 300);
    // вход: нет
    // выход: нет
    // назначение: отменить устаревший поиск при новом вводе или переходе
    return function cancelSearch() {
      window.clearTimeout(timer);
    };
  }, [searchInput, waitingForSearch]);

  // вход: нет
  // выход: нет
  // назначение: вернуться на последнюю существующую страницу после удаления записи
  useEffect(function correctPage() {
    if (outOfRange) setFilters({ ...filters, page: pageCount });
  }, [outOfRange, filters, pageCount]);

  // вход: event — изменение поискового поля
  // выход: нет
  // назначение: показать ввод сразу, не запрашивая API на каждое нажатие клавиши
  function changeSearch(event: ChangeEvent<HTMLInputElement>) {
    setSearchInput(event.target.value);
  }

  // вход: groupId — идентификатор группы или null для общего списка
  // выход: нет
  // назначение: применить группу вместе с текущей строкой поиска
  function selectGroup(groupId: number | null) {
    setFilters({ search: searchInput.trim(), groupId, page: 1 });
  }

  // вход: page — номер новой страницы
  // выход: нет
  // назначение: сменить страницу, сохранив поиск и группу
  function selectPage(page: number) {
    setFilters({ ...filters, page });
  }

  // вход: next — вид диалога и его данные
  // выход: нет
  // назначение: открыть рабочий диалог и убрать уведомление о предыдущем действии
  function openOverlay(next: Overlay) {
    setNotice("");
    setOverlay(next);
  }

  // вход: нет
  // выход: нет
  // назначение: открыть создание контакта
  function createContact() {
    openOverlay({ kind: "contact" });
  }

  // вход: нет
  // выход: нет
  // назначение: предложить создание группы из пустого справочника
  function createGroup() {
    openOverlay({ kind: "group" });
  }

  // вход: нет
  // выход: нет
  // назначение: закрыть рабочий диалог
  function closeOverlay() {
    setOverlay(null);
  }

  // вход: message — сообщение об успешном изменении контакта
  // выход: нет
  // назначение: обновить список контактов после изменения на сервере
  function contactSaved(message: string) {
    closeOverlay();
    setNotice(message);
    contacts.reload();
  }

  // вход: message — сообщение об успешном изменении группы
  // выход: нет
  // назначение: обновить навигацию после изменения списка групп
  function groupSaved(message: string) {
    closeOverlay();
    setNotice(message);
    groups.reload();
  }

  // вход: нет
  // выход: нет
  // назначение: обновить контакты после удаления
  function contactDeleted() {
    contactSaved("Контакт удалён.");
  }

  // вход: нет
  // выход: нет
  // назначение: убрать фильтр, если выбранная группа только что удалена
  function groupDeleted() {
    if (overlay?.kind === "deleteGroup" && overlay.group.id === filters.groupId) selectGroup(null);
    groupSaved("Группа удалена.");
  }

  const canCreateContact = groupItems.length > 0;
  const loading = groups.loading || contacts.loading || outOfRange || waitingForSearch;
  const loadError = groups.error ?? (waitingForSearch ? null : contacts.error);
  const empty = !loading && !loadError && contacts.data?.items.length === 0;
  const filtered = Boolean(filters.search) || filters.groupId !== null;

  return (
    <div className="workspace">
      <GroupSidebar groups={groupItems} selected={filters.groupId} onSelect={selectGroup} onOpen={openOverlay} />
      <main id="main-content" className="main-panel" tabIndex={-1}>
        <div className="page-heading">
          <div>
            <h1>Контакты</h1>
            {!loading && !loadError && contacts.data && <p className="muted">Найдено: {contacts.data.total}</p>}
          </div>
          {canCreateContact && <button type="button" className="button primary" onClick={createContact}><span aria-hidden="true">＋</span> Добавить контакт</button>}
        </div>
        <div className="search-field">
          <span className="search-icon" aria-hidden="true" />
          <label className="sr-only" htmlFor="contact-search">Поиск контактов</label>
          <input type="search" id="contact-search" value={searchInput} onChange={changeSearch} maxLength={120}
            placeholder="Поиск по имени или телефону" />
        </div>
        {notice && <p className="notice" role="status">{notice}</p>}
        {loadError && (
          <div className="error-box" role="alert">
            <p>{loadError}</p>
            <button type="button" className="button secondary" onClick={groups.error ? groups.reload : contacts.reload}>Повторить</button>
          </div>
        )}
        {!loadError && loading && <p className="status-panel muted" role="status">Загрузка контактов…</p>}
        {empty && (
          <section className="status-panel empty-state">
            <span className="empty-icon book-icon" aria-hidden="true" />
            {filtered ? <h2>Контакты не найдены</h2> : <h2>Пока нет контактов</h2>}
            {!canCreateContact && <p className="muted">Сначала создайте группу, чтобы добавить контакт.</p>}
            {!canCreateContact && <button type="button" className="button primary" onClick={createGroup}>Создать группу</button>}
            {canCreateContact && !filtered && <button type="button" className="button primary" onClick={createContact}>Добавить первый контакт</button>}
          </section>
        )}
        {!loading && !loadError && contacts.data && contacts.data.items.length > 0 && (
          <ContactList page={contacts.data} groups={groupItems} pageCount={pageCount} onPage={selectPage} onOpen={openOverlay} />
        )}
      </main>
      {overlay?.kind === "contact" && <ContactForm contact={overlay.contact} groups={groupItems} selectedGroup={filters.groupId} onClose={closeOverlay} onSaved={contactSaved} />}
      {overlay?.kind === "group" && <GroupForm group={overlay.group} onClose={closeOverlay} onSaved={groupSaved} />}
      {overlay?.kind === "deleteContact" && <DeleteDialog kind="contact" entry={overlay.contact} onClose={closeOverlay} onDeleted={contactDeleted} />}
      {overlay?.kind === "deleteGroup" && <DeleteDialog kind="group" entry={overlay.group} onClose={closeOverlay} onDeleted={groupDeleted} />}
    </div>
  );
}
