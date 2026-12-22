import sqlite3
import re
from pathlib import Path
from datetime import date, datetime
from contextlib import contextmanager
import pandas as pd
import streamlit as st

BASE = Path(__file__).resolve().parent
DB = BASE / "biological_samples.db"
BACKUPS = BASE / "backups"

st.set_page_config(page_title="Biological Sample Manager", page_icon="🧫", layout="wide")

st.markdown("""
<style>
header[data-testid="stHeader"] {
  position: relative;
  background: transparent;
  box-shadow: none;
}

[data-testid="stAppViewContainer"] {
  overflow-x: hidden;
  overflow-y: auto;
}

main[data-testid="stMain"] {
  height: auto;
  max-height: none;
  overflow: visible;
  flex: 0 0 auto;
}

.block-container {
  max-width: 1240px;
  padding-top: 1.8rem;
  padding-bottom: 3.5rem;
}

.bsm-header {
  display: block;
  margin-bottom: 1.35rem;
  padding: 0.15rem 0 1.35rem;
  border-bottom: 1px solid color-mix(in srgb, currentColor 14%, transparent);
}

.bsm-title {
  margin: 0;
  font-size: clamp(1.8rem, 3vw, 2.35rem);
  line-height: 1.12;
  letter-spacing: -0.035em;
}

.bsm-title a {
  display: none !important;
}

.bsm-subtitle {
  max-width: 560px;
  margin: 0.55rem 0 0;
  opacity: 0.76;
  font-size: 0.92rem;
  line-height: 1.55;
}

[data-testid="stMetric"] {
  position: relative;
  overflow: hidden;
  padding: 1rem 1.05rem 0.95rem;
  border: 1px solid color-mix(in srgb, currentColor 14%, transparent);
  border-radius: 10px;
  background: color-mix(in srgb, Canvas 97%, CanvasText 3%);
  box-shadow: 0 3px 12px color-mix(in srgb, CanvasText 5%, transparent);
}

[data-testid="stMetric"]:after {
  content: "";
  position: absolute;
  inset: auto 0 0;
  height: 1px;
  background: color-mix(in srgb, currentColor 14%, transparent);
}

[data-testid="stMetricLabel"] {
  opacity: 0.76;
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.035em;
  text-transform: uppercase;
}

[data-testid="stMetricValue"] {
  font-size: 1.72rem;
  font-weight: 720;
  letter-spacing: -0.03em;
}

[role="tablist"] {
  gap: 0.28rem;
  border-bottom: 1px solid color-mix(in srgb, currentColor 14%, transparent);
  margin-top: 0.65rem;
}

[role="tab"] {
  height: 3.15rem;
  padding: 0 0.9rem;
  font-size: 0.92rem;
  font-weight: 650;
}

[role="tab"]:hover {
  border-radius: 8px 8px 0 0;
}

[data-testid="stSegmentedControl"] {
  margin: 0.25rem 0 0.65rem;
}

[data-testid="stForm"] {
  margin: 0.35rem 0 1.15rem;
  padding: 1.25rem 1.25rem 1.05rem;
  border: 1px solid color-mix(in srgb, currentColor 14%, transparent);
  border-radius: 10px;
  background: color-mix(in srgb, Canvas 97%, CanvasText 3%);
  box-shadow: 0 3px 14px color-mix(in srgb, CanvasText 5%, transparent);
}

[data-testid="stForm"] [data-testid="stFormSubmitButton"] {
  padding-top: 0.35rem;
}

div[data-testid="stTextInput"] input,
div[data-testid="stNumberInput"] input,
div[data-testid="stDateInput"] input,
div[data-testid="stTextArea"] textarea,
div[data-testid="stSelectbox"] > div,
div[data-testid="stMultiSelect"] > div {
  border-radius: 7px;
}

.stButton > button,
.stFormSubmitButton > button {
  min-height: 2.55rem;
  border-radius: 7px;
  font-weight: 700;
  transition: transform 120ms ease, box-shadow 120ms ease;
}

.stButton > button:hover,
.stFormSubmitButton > button:hover {
  box-shadow: 0 3px 8px color-mix(in srgb, CanvasText 10%, transparent);
  transform: translateY(-1px);
}

[data-testid="stDataFrame"] {
  overflow: hidden;
  border-radius: 9px;
  box-shadow: 0 3px 12px color-mix(in srgb, CanvasText 5%, transparent);
}

[data-testid="stCaptionContainer"] {
  opacity: 0.78;
  font-size: 0.82rem;
}

div[data-testid="stAlert"] {
  border-radius: 10px;
  border-width: 1px;
  border-left-width: 3px;
}

div[data-testid="stAlert"][data-baseweb="notification"] {
  box-shadow: none;
}

hr {
  margin: 1.25rem 0;
}

@media (max-width: 640px) {
  .block-container {
    padding: 1.25rem 0.75rem 2.5rem;
  }
  .bsm-title {
    font-size: 1.55rem;
  }
}
</style>
""", unsafe_allow_html=True)

@contextmanager
def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()

def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS studies(
          study_id TEXT PRIMARY KEY COLLATE NOCASE,
          study_name TEXT NOT NULL, description TEXT DEFAULT '',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS study_sample_defaults(
          study_id TEXT NOT NULL COLLATE NOCASE,
          organ_id INTEGER NOT NULL,
          fixative_id INTEGER NOT NULL,
          PRIMARY KEY(study_id,organ_id,fixative_id),
          FOREIGN KEY(study_id) REFERENCES studies(study_id)
            ON UPDATE CASCADE ON DELETE RESTRICT,
          FOREIGN KEY(organ_id) REFERENCES organs(organ_id) ON DELETE RESTRICT,
          FOREIGN KEY(fixative_id) REFERENCES fixatives(fixative_id) ON DELETE RESTRICT);
        CREATE TABLE IF NOT EXISTS mice(
          mouse_id TEXT PRIMARY KEY COLLATE NOCASE,
          study_id TEXT NOT NULL COLLATE NOCASE,
          strain_group TEXT DEFAULT '', notes TEXT DEFAULT '',
          naive INTEGER NOT NULL DEFAULT 0 CHECK (naive IN (0, 1)),
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY(study_id) REFERENCES studies(study_id)
            ON UPDATE CASCADE ON DELETE RESTRICT);
        CREATE TABLE IF NOT EXISTS organs(
          organ_id INTEGER PRIMARY KEY AUTOINCREMENT,
          organ_name TEXT NOT NULL UNIQUE COLLATE NOCASE,
          detail TEXT DEFAULT '', notes TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS fixatives(
          fixative_id INTEGER PRIMARY KEY AUTOINCREMENT,
          fixative_name TEXT NOT NULL UNIQUE COLLATE NOCASE,
          formulation TEXT DEFAULT '', notes TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS samples(
          sample_number INTEGER PRIMARY KEY AUTOINCREMENT,
          sample_id TEXT NOT NULL UNIQUE,
          collection_date TEXT NOT NULL,
          mouse_id TEXT NOT NULL, organ_id INTEGER NOT NULL,
          fixative_id INTEGER NOT NULL, notes TEXT DEFAULT '',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY(mouse_id) REFERENCES mice(mouse_id)
            ON UPDATE CASCADE ON DELETE RESTRICT,
          FOREIGN KEY(organ_id) REFERENCES organs(organ_id) ON DELETE RESTRICT,
          FOREIGN KEY(fixative_id) REFERENCES fixatives(fixative_id) ON DELETE RESTRICT);
        CREATE TABLE IF NOT EXISTS audit_log(
          audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
          event_time TEXT DEFAULT CURRENT_TIMESTAMP, action TEXT NOT NULL,
          entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, details TEXT DEFAULT '');
        """)
        c.execute("CREATE INDEX IF NOT EXISTS ix_sample_date ON samples(collection_date)")
        c.execute("CREATE INDEX IF NOT EXISTS ix_sample_mouse ON samples(mouse_id)")
init()

def log(c, action, typ, ident, detail=""):
    c.execute("INSERT INTO audit_log(action,entity_type,entity_id,details) VALUES(?,?,?,?)",
              (action,typ,str(ident),detail))

def options(table, idcol, namecol):
    with db() as c:
        return [(r[0],r[1]) for r in c.execute(f"SELECT {idcol},{namecol} FROM {table} ORDER BY {namecol}")]

def mouse_options():
    with db() as c:
        rows=c.execute("SELECT mouse_id,study_id FROM mice ORDER BY mouse_id").fetchall()
    return [(row["mouse_id"],row["study_id"]) for row in rows]

def df(sql, args=()):
    with db() as c:
        return pd.read_sql_query(sql,c,params=args)

def sample_id(c):
    r=c.execute("SELECT seq FROM sqlite_sequence WHERE name='samples'").fetchone()
    return f"SMP-{((r[0] if r else 0)+1):06d}"

def study_combinations(study_id):
    with db() as c:
        rows=c.execute("""SELECT o.organ_name,fx.fixative_name
                          FROM study_sample_defaults d
                          JOIN organs o ON o.organ_id=d.organ_id
                          JOIN fixatives fx ON fx.fixative_id=d.fixative_id
                          WHERE d.study_id=?
                          ORDER BY o.organ_name,fx.fixative_name""",(study_id,)).fetchall()
    return [(row["organ_name"],row["fixative_name"]) for row in rows]

def replace_study_combinations(c, study_id, combinations):
    if len(set(combinations))!=len(combinations):
        raise ValueError("A study cannot contain duplicate standard combinations.")
    c.execute("DELETE FROM study_sample_defaults WHERE study_id=?",(study_id,))
    c.executemany("""INSERT INTO study_sample_defaults(study_id,organ_id,fixative_id)
                     VALUES(?,?,?)""",
                  [(study_id,organ_id,fixative_id)
                   for organ_id,fixative_id in combinations])

def combination_ids(frame, organ_ids, fixative_ids):
    combinations=[]
    for _,row in frame.iterrows():
        organ=row["Organ"]
        fixative=row["Fixative"]
        organ_empty=pd.isna(organ) or not str(organ).strip()
        fixative_empty=pd.isna(fixative) or not str(fixative).strip()
        if organ_empty and fixative_empty:
            continue
        if organ_empty or fixative_empty:
            raise ValueError("Each combination needs both an organ and a fixative.")
        if organ not in organ_ids or fixative not in fixative_ids:
            raise ValueError("Choose an available organ and fixative for each combination.")
        combinations.append((organ_ids[organ],fixative_ids[fixative]))
    return combinations

def clear_combination_editor(key):
    st.session_state.pop(f"{key}_rows",None)
    version_key=f"{key}_version"
    st.session_state[version_key]=st.session_state.get(version_key,0)+1

def combination_editor(label, initial, organs, fixatives, key):
    st.caption(label)
    rows_key=f"{key}_rows"
    version_key=f"{key}_version"
    version=st.session_state.get(version_key,0)
    initial_frame=st.session_state.get(
        rows_key,pd.DataFrame(initial,columns=["Organ","Fixative"]))
    editor_frame=initial_frame.copy()
    editor_frame["Remove"]=":material/close:"
    remove_key=f"{key}_remove_{version}"
    edited=st.data_editor(
        editor_frame,
        column_config={
            "Organ":st.column_config.SelectboxColumn(
            "Organ",options=organs,required=True,width=200),
            "Fixative":st.column_config.SelectboxColumn(
            "Fixative",options=fixatives,required=True,width=200),
            "Remove":st.column_config.ButtonColumn(
                "",type="tertiary",width=40,
                help="Remove this sample combination",key=remove_key)},
        num_rows="dynamic",hide_index=True,key=f"{key}_editor_{version}",
        width="content")
    clicked=st.session_state.get(remove_key)
    if clicked is not None:
        edited_rows=edited[["Organ","Fixative"]]
        row_index=clicked["row"]
        if row_index < 0 or row_index >= len(edited_rows):
            raise ValueError("The selected sample combination no longer exists.")
        st.session_state[rows_key]=(
            edited_rows.drop(index=row_index).reset_index(drop=True))
        st.session_state[version_key]=version+1
        st.rerun()
    edited_rows=edited[["Organ","Fixative"]]
    if len(edited_rows)!=len(initial_frame):
        st.session_state[rows_key]=edited_rows.reset_index(drop=True)
        st.session_state[version_key]=version+1
        st.rerun()
    return edited_rows

def add_samples(dt, mouse_id, combinations, notes):
    if not combinations:
        raise ValueError("Add at least one sample.")
    with db() as c:
        mouse=c.execute(
            "SELECT study_id,mouse_id FROM mice WHERE mouse_id=?",(mouse_id,)).fetchone()
        if not mouse:
            raise ValueError("Mouse does not exist.")
        sample_ids=[]
        for organ,fixative in combinations:
            sid=sample_id(c)
            c.execute("""INSERT INTO samples(
                          sample_id,collection_date,mouse_id,organ_id,fixative_id,notes)
                          VALUES(?,?,?,?,?,?)""",
                      (sid,dt.isoformat(),mouse_id,organ,fixative,notes.strip()))
            log(c,"CREATE","sample",sid,
                f"mouse={mouse['mouse_id']}; study={mouse['study_id']}; "
                f"organ={organ}; fixative={fixative}")
            sample_ids.append(sid)
        return sample_ids

TEXT_SEARCH_HELP=(
    "Search is case-insensitive. Use AND/OR between terms; AND is evaluated before OR. "
    'Use double quotes for a phrase containing AND/OR, e.g. "research and development". '
    "Parentheses are unsupported; rewrite (A OR B) AND C as A AND C OR B AND C.")

def parse_text_query(query):
    if not query.strip():
        return []
    if query.count('"')%2:
        raise ValueError("Close the quoted phrase in the text search.")
    tokens=re.findall(r'"[^"]*"|\S+',query)
    parts=[]
    phrase=[]
    for token in tokens:
        if token.startswith('"') and token.endswith('"'):
            value=token[1:-1].strip()
            if not value:
                raise ValueError("Quoted search phrases cannot be empty.")
            phrase.append(value)
        elif token.upper() in ("AND","OR"):
            if not phrase:
                raise ValueError("Place AND/OR between non-empty search terms.")
            parts.extend((" ".join(phrase),token.upper()))
            phrase=[]
        else:
            phrase.append(token)
    if not phrase:
        raise ValueError("Place AND/OR between non-empty search terms.")
    parts.append(" ".join(phrase))
    clauses=[[]]
    for index,part in enumerate(parts):
        if index%2==0:
            clauses[-1].append(part)
        elif part=="OR":
            clauses.append([])
    return clauses

def text_query_mask(frame,query,columns):
    clauses=parse_text_query(query)
    matches=pd.Series(False,index=frame.index)
    if not clauses:
        return ~matches
    values=frame[columns].fillna("").astype(str)
    for terms in clauses:
        clause_matches=pd.Series(True,index=frame.index)
        for term in terms:
            term_matches=pd.Series(False,index=frame.index)
            for column in columns:
                term_matches|=values[column].str.contains(
                    term,case=False,regex=False)
            clause_matches&=term_matches
        matches|=clause_matches
    return matches

def sample_search(f):
    q="""SELECT s.sample_id AS 'Sample ID',s.collection_date AS 'Date',
         st.study_id AS 'Study ID',m.mouse_id AS 'Mouse ID',
         o.organ_name AS 'Organ',fx.fixative_name AS 'Fixative',s.notes AS 'Notes'
         FROM samples s JOIN mice m ON m.mouse_id=s.mouse_id
         JOIN studies st ON st.study_id=m.study_id
         JOIN organs o ON o.organ_id=s.organ_id
         JOIN fixatives fx ON fx.fixative_id=s.fixative_id WHERE 1=1"""
    p=[]
    for key,cond,val in [
        ("from"," AND s.collection_date>=?",f.get("from")),
        ("to"," AND s.collection_date<=?",f.get("to"))]:
        if val not in (None,""): q+=cond; p.append(val.isoformat() if key in ("from","to") else val)
    for key,col in [
        ("study","st.study_id"),("mouse","m.mouse_id"),
        ("organ","o.organ_id"),("fix","fx.fixative_id")]:
        values=f.get(key)
        if values is None or values == "":
            continue
        if not isinstance(values,(list,tuple,set)): values=[values]
        if values:
            q+=f" AND {col} IN ({','.join('?' for _ in values)})"
            p.extend(values)
    result=df(q+" ORDER BY s.sample_id ASC",tuple(p))
    if f.get("notes"):
        result=result[text_query_mask(result,f["notes"],["Notes"])]
    if f.get("text"):
        result=result[text_query_mask(result,f["text"],result.columns.tolist())]
    return result.reset_index(drop=True)

def clear_search_filters():
    for key in ("search_from","search_to"):
        st.session_state[key] = None
    for key in ("search_study","search_mouse","search_organ","search_fix"):
        st.session_state[key] = []
    st.session_state["search_text"] = ""
    st.session_state["search_notes"] = ""
    st.session_state["filters"] = {}
    clear_table_selection("search_results_table")

def clear_table_selection(key):
    if key in st.session_state:
        st.session_state[key]={"selection":{"rows":[]}}

def clear_record_selections():
    st.session_state["active_record_action"]=None
    for key in (
        "search_results_table","manage_studies","manage_mice",
        "manage_organs","manage_fixatives"):
        clear_table_selection(key)

def clear_category_search(filters_key,widget_defaults,table_key):
    for widget_key,default in widget_defaults:
        st.session_state[widget_key]=list(default) if isinstance(default,list) else default
    st.session_state[filters_key]={"selectors":{},"text_fields":{},"text":""}
    clear_table_selection(table_key)
    st.session_state["active_record_action"]=None

def category_search_controls(frame,entity,selectors,text_columns,show_search=True):
    filters_key=f"category_filters_{entity}"
    table_key=f"manage_{entity}"
    text_key=f"category_search_text_{entity}"
    st.session_state.setdefault(
        filters_key,{"selectors":{},"text_fields":{},"text":""})
    if not show_search:
        return frame
    selector_keys={}
    widget_defaults=[]
    text_filter_columns=[
        column for column in frame.columns
        if str(column).casefold() in {"description","notes"}]
    text_filter_keys={}
    for label,column,key_suffix in selectors:
        widget_key=f"category_filter_{entity}_{key_suffix}"
        selector_keys[column]=widget_key
        widget_defaults.append((widget_key,[]))
        st.session_state.setdefault(widget_key,[])
    for column in text_filter_columns:
        widget_key=f"category_text_filter_{entity}_{column.casefold()}"
        text_filter_keys[column]=widget_key
        widget_defaults.append((widget_key,""))
        st.session_state.setdefault(widget_key,"")
    widget_defaults.append((text_key,""))
    st.session_state.setdefault(text_key,"")
    with st.form(f"category_search_form_{entity}"):
        for start in range(0,len(selectors),3):
            selector_row=selectors[start:start+3]
            input_columns=st.columns(len(selector_row))
            for input_column,(label,column,_) in zip(input_columns,selector_row):
                values=frame[column].dropna().drop_duplicates().tolist()
                input_column.multiselect(label,values,key=selector_keys[column])
        for column,widget_key in text_filter_keys.items():
            st.text_input(
                f"{column} contains",key=widget_key,help=TEXT_SEARCH_HELP)
        st.text_input("Free-text search",key=text_key,help=TEXT_SEARCH_HELP)
        search_col,clear_col,_=st.columns([1,1.25,7])
        search=search_col.form_submit_button(
            "Search",type="primary",key=f"category_search_button_{entity}",
            use_container_width=True)
        clear_col.form_submit_button(
            "Clear filters",key=f"category_clear_button_{entity}",
            on_click=clear_category_search,
            args=(filters_key,widget_defaults,table_key),
            use_container_width=True)
    if search:
        text_queries=[
            st.session_state[widget_key] for widget_key in text_filter_keys.values()]
        text_queries.append(st.session_state[text_key])
        try:
            for query in text_queries:
                parse_text_query(query)
        except ValueError as error:
            st.error(str(error))
        else:
            st.session_state[filters_key]={
                "selectors":{
                    column:st.session_state[widget_key]
                    for column,widget_key in selector_keys.items()},
                "text_fields":{
                    column:st.session_state[widget_key].strip()
                    for column,widget_key in text_filter_keys.items()},
                "text":st.session_state[text_key].strip()}
            clear_table_selection(table_key)
            st.session_state["active_record_action"]=None
    filters=st.session_state[filters_key]
    active_selectors={
        column:values for column,values in filters["selectors"].items()
        if column in selector_keys}
    if active_selectors!=filters["selectors"]:
        filters={**filters,"selectors":active_selectors}
        st.session_state[filters_key]=filters
    filtered=frame
    for column,values in filters["selectors"].items():
        if values:
            filtered=filtered[filtered[column].isin(values)]
    active_text_fields={
        column:term for column,term in filters.get("text_fields",{}).items()
        if column in text_filter_keys}
    if active_text_fields!=filters.get("text_fields",{}):
        filters={**filters,"text_fields":active_text_fields}
        st.session_state[filters_key]=filters
    try:
        for column,term in active_text_fields.items():
            if term:
                filtered=filtered[text_query_mask(filtered,term,[column])]
        search_text=filters["text"]
        if search_text:
            filtered=filtered[text_query_mask(filtered,search_text,text_columns)]
    except ValueError as error:
        st.error(str(error))
        filtered=filtered.iloc[0:0]
    return filtered.reset_index(drop=True)

def native_table(frame,key,selectable=True):
    if frame.empty:
        return frame.iloc[0:0].copy()
    styled=frame.style
    left_aligned_ids=[
        column for column in frame.columns
        if str(column).casefold()=="id"
        or str(column).casefold().endswith((" id","_id"))]
    if left_aligned_ids:
        id_header_styles=[
            {"selector":f"th.col{index}","props":[("text-align","left")]}
            for index,column in enumerate(frame.columns)
            if column in left_aligned_ids]
        styled=styled.set_table_styles(id_header_styles,overwrite=False)
        styled=styled.set_properties(subset=left_aligned_ids,**{"text-align":"left"})
    table_options={
        "width":"stretch",
        "height":"auto",
        "hide_index":True,
        "key":key,
    }
    if selectable:
        table_options.update(on_select="rerun",selection_mode="multi-row")
    table=st.dataframe(styled,**table_options)
    if not selectable:
        return frame.iloc[0:0].copy()
    return frame.iloc[table.selection.rows].copy()

def delete_category_records(table,id_column,record_ids,entity,blocked_message):
    try:
        with db() as c:
            for record_id in record_ids:
                if isinstance(id_column,tuple):
                    where=" AND ".join(f"{column}=?" for column in id_column)
                    values=tuple(record_id)
                    entity_id=" — ".join(str(value) for value in record_id)
                else:
                    where=f"{id_column}=?"
                    values=(record_id,)
                    entity_id=record_id
                result=c.execute(f"DELETE FROM {table} WHERE {where}",values)
                if result.rowcount==0:
                    raise sqlite3.IntegrityError(
                        f"The selected {entity} {entity_id} no longer exists.")
                log(c,"DELETE",entity,entity_id,f"{entity.title()} record deleted")
    except sqlite3.IntegrityError:
        st.error(blocked_message)
        return
    st.session_state["active_record_action"]=None
    st.success(f"{len(record_ids)} {entity} record(s) deleted.")
    st.rerun()

def delete_samples(sample_ids):
    try:
        with db() as c:
            for sample_id in sample_ids:
                deleted=c.execute("DELETE FROM samples WHERE sample_id=?",(sample_id,))
                if deleted.rowcount==0:
                    raise sqlite3.IntegrityError(
                        f"Sample {sample_id} no longer exists.")
                log(c,"DELETE","sample",sample_id,"Sample record deleted")
    except sqlite3.IntegrityError as e:
        st.error(f"Unable to delete selected samples: {e}")
        return
    st.session_state["active_record_action"]=None
    st.success(f"{len(sample_ids)} sample(s) deleted.")
    st.rerun()

def record_action_buttons(entity,record_ids):
    action_key="active_record_action"
    ids=tuple(sorted(str(record_id) for record_id in record_ids))
    active=st.session_state.get(action_key)
    if active and active["entity"]==entity and active["ids"]!=ids:
        st.session_state[action_key]=None
        active=None
    if not record_ids:
        return None
    selection_key=repr(ids)
    edit_col,delete_col,_=st.columns([1,1.3,6])
    edit=edit_col.button("Edit selected",key=f"edit_{entity}_{selection_key}",
                         disabled=len(record_ids)!=1,use_container_width=True)
    delete=delete_col.button("Delete selected",key=f"delete_{entity}_{selection_key}",
                             use_container_width=True)
    if edit:
        if active and active["entity"]==entity and active["mode"]=="edit" and active["ids"]==ids:
            st.session_state[action_key]=None
        else:
            st.session_state[action_key]={"entity":entity,"mode":"edit","ids":ids}
    elif delete:
        if active and active["entity"]==entity and active["mode"]=="delete" and active["ids"]==ids:
            st.session_state[action_key]=None
        else:
            checkbox_key=f"confirm_delete_checkbox_{entity}_{selection_key}"
            st.session_state[checkbox_key]=False
            st.session_state[action_key]={"entity":entity,"mode":"delete","ids":ids}
    active=st.session_state.get(action_key)
    if active and active["entity"]==entity and active["ids"]==ids:
        return active["mode"]
    return None

def delete_confirmation_dialog(entity,record_ids,message,delete_action):
    selection_key=repr(tuple(sorted(str(record_id) for record_id in record_ids)))
    with st.container(border=True):
        st.warning(message)
        confirmed=st.checkbox(
            f"Confirm permanent deletion of {len(record_ids)} selected record(s)",
            key=f"confirm_delete_checkbox_{entity}_{selection_key}")
        confirm_col,cancel_col=st.columns(2)
        confirm=confirm_col.button(
            "Confirm delete",key=f"confirm_delete_{entity}_{selection_key}",
            type="primary",disabled=not confirmed,use_container_width=True)
        cancel=cancel_col.button(
            "Cancel",key=f"cancel_delete_{entity}_{selection_key}",
            use_container_width=True)
    if cancel:
        st.session_state["active_record_action"]=None
        st.rerun()
    if confirm:
        delete_action()

st.markdown("""
<div class="bsm-header">
  <div>
    <h1 class="bsm-title">Biological Sample Manager</h1>
    <p class="bsm-subtitle">A local record for studies, mice, organs, fixatives, and collected samples.</p>
  </div>
</div>
""", unsafe_allow_html=True)
with db() as c:
    metrics=[("Samples",c.execute("SELECT COUNT(*) FROM samples").fetchone()[0]),
             ("Studies",c.execute("SELECT COUNT(*) FROM studies").fetchone()[0]),
             ("Mice",c.execute("SELECT COUNT(*) FROM mice").fetchone()[0]),
             ("Organs",c.execute("SELECT COUNT(*) FROM organs").fetchone()[0]),
             ("Fixatives",c.execute("SELECT COUNT(*) FROM fixatives").fetchone()[0])]
cols=st.columns(5)
for col,(label,val) in zip(cols,metrics): col.metric(label,val)

t_samples,t_studies,t_mice,t_organs,t_fixatives,t_admin=st.tabs(
    ["Samples","Studies","Mice","Organs","Fixatives","Admin"],
    key="main_tabs",on_change=clear_record_selections)

with t_samples:
    sample_mode=st.segmented_control(
        "View",["Search","Add samples"],default=None,key="sample_mode",
        on_change=clear_record_selections,label_visibility="collapsed",
        width="stretch")
    if "filters" not in st.session_state:
        st.session_state.filters={}
    if sample_mode=="Add samples":
        if st.session_state.pop("reset_sample_form",False):
            previous_mouse=st.session_state.get("sample_mouse")
            if previous_mouse:
                clear_combination_editor(f"sample_entries_{previous_mouse}")
            for key in ("sample_date","sample_notes"):
                st.session_state.pop(key,None)
        mice=mouse_options()
        organs=options("organs","organ_id","organ_name")
        fixes=options("fixatives","fixative_id","fixative_name")
        if not mice or not organs or not fixes:
            st.info("First add at least one study, mouse, organ, and fixative.")
        else:
            mm={mouse_id:study_id for mouse_id,study_id in mice}
            om={label:ident for ident,label in organs}
            fm={label:ident for ident,label in fixes}
            with st.container(border=True):
                mouse_col,study_col=st.columns(2)
                mouse=mouse_col.selectbox(
                    "Mouse ID",list(mm),key="sample_mouse")
                study_col.text_input(
                    "Study ID",mm[mouse],disabled=True,
                    key=f"sample_study_id_{mouse}")
                default_combinations=study_combinations(mm[mouse])
                dt=st.date_input("Sample date",date.today(),key="sample_date")
                st.caption(
                    "Standard combinations for this mouse's study are prefilled. "
                    "Edit, add, or remove rows for these samples.")
                entries=combination_editor(
                    "Samples to add",default_combinations,list(om),list(fm),
                    f"sample_entries_{mouse}")
                notes=st.text_area(
                    "Notes for these samples (optional)",key="sample_notes")
                go=st.button(
                    "Add samples",type="primary",use_container_width=True,
                    key="submit_samples")
            if go:
                try:
                    combinations=combination_ids(entries,om,fm)
                    created=add_samples(dt,mouse,combinations,notes)
                    st.success(
                        f"Added {len(created)} sample(s): "
                        f"{', '.join(created)}.")
                    st.session_state["reset_sample_form"]=True
                    st.rerun()
                except Exception as e: st.error(str(e))

    if sample_mode=="Search":
        studies=options("studies","study_id","study_id")
        mice=mouse_options()
        organs=options("organs","organ_id","organ_name")
        fixes=options("fixatives","fixative_id","fixative_name")
        with st.form("search"):
            a,b,c=st.columns(3)
            with a:
                dfrom=st.date_input("Date from",value=None,key="search_from")
                study=st.multiselect("Study", [x[1] for x in studies],key="search_study")
            with b:
                dto=st.date_input("Date to",value=None,key="search_to")
                mouse=st.multiselect("Mouse", [x[0] for x in mice],key="search_mouse")
            with c:
                organ=st.multiselect("Organ", [x[1] for x in organs],key="search_organ")
                fix=st.multiselect("Fixative", [x[1] for x in fixes],key="search_fix")
            notes_term=st.text_input(
                "Notes contains",key="search_notes",help=TEXT_SEARCH_HELP)
            term=st.text_input(
                "Free-text search",key="search_text",help=TEXT_SEARCH_HELP)
            search_col,clear_col,_=st.columns([1,1.25,7])
            run=search_col.form_submit_button(
                "Search",type="primary",use_container_width=True)
            clear_col.form_submit_button(
                "Clear filters",on_click=clear_search_filters,
                use_container_width=True)
        if "filters" not in st.session_state: st.session_state.filters={}
        if run:
            try:
                parse_text_query(notes_term)
                parse_text_query(term)
            except ValueError as error:
                st.error(str(error))
            else:
                st.session_state.filters={
                    "from":dfrom,"to":dto,
                    "study":[x[0] for x in studies if x[1] in study],
                    "mouse":[x[0] for x in mice if x[0] in mouse],
                    "organ":[x[0] for x in organs if x[1] in organ],
                    "fix":[x[0] for x in fixes if x[1] in fix],
                    "notes":notes_term.strip(),"text":term.strip()}
                clear_table_selection("search_results_table")
    sample_filters=st.session_state.filters if sample_mode=="Search" else {}
    try:
        result=sample_search(sample_filters)
    except ValueError as error:
        st.error(str(error))
        sample_filters={
            key:value for key,value in sample_filters.items()
            if key not in ("notes","text")}
        result=sample_search(sample_filters)
    st.caption(f"{len(result)} matching sample(s)")
    result=result.reset_index(drop=True)
    st.caption("Select one sample to edit, or select multiple samples to delete.")
    selected_rows=native_table(result,"search_results_table")
    selected_ids=selected_rows["Sample ID"].tolist()
    sample_action=record_action_buttons("sample",selected_ids)
    if sample_action=="delete":
        delete_confirmation_dialog(
            "sample",selected_ids,
            f"Permanently delete {len(selected_ids)} selected sample(s)? This cannot be undone.",
            lambda:delete_samples(selected_ids))
    if sample_action=="edit":
        chosen=selected_ids[0]
        with db() as c:
            current=c.execute("SELECT * FROM samples WHERE sample_id=?",(chosen,)).fetchone()
        if current is None:
            st.error("The selected sample no longer exists.")
            st.session_state["active_record_action"]=None
        else:
            mice=mouse_options()
            organs=options("organs","organ_id","organ_name")
            fixes=options("fixatives","fixative_id","fixative_name")
            organ_labels={label:ident for ident,label in organs}
            fixative_labels={label:ident for ident,label in fixes}
            mouse_ids=[mouse_id for mouse_id,_ in mice]
            organ_by_id={ident:label for label,ident in organ_labels.items()}
            fixative_by_id={ident:label for label,ident in fixative_labels.items()}
            study_by_mouse=dict(mice)
            with st.container(border=True):
                mouse_col,study_col=st.columns(2)
                edited_mouse=mouse_col.selectbox(
                    "Mouse",mouse_ids,
                    index=mouse_ids.index(current["mouse_id"]),
                    key=f"sample_mouse_{chosen}")
                study_col.text_input(
                    "Study ID",study_by_mouse[edited_mouse],disabled=True,
                    key=f"sample_study_id_{chosen}_{edited_mouse}")
                organ_col,fixative_col=st.columns(2)
                edited_organ=organ_col.selectbox(
                    "Organ",list(organ_labels),
                    index=list(organ_labels).index(organ_by_id[current["organ_id"]]),
                    key=f"sample_organ_{chosen}")
                edited_fixative=fixative_col.selectbox(
                    "Fixative",list(fixative_labels),
                    index=list(fixative_labels).index(fixative_by_id[current["fixative_id"]]),
                    key=f"sample_fixative_{chosen}")
                edited_date=st.date_input(
                    "Date",date.fromisoformat(current["collection_date"]),
                    key=f"sample_date_{chosen}")
                edited_notes=st.text_area("Notes",current["notes"] or "",
                                          key=f"sample_notes_{chosen}")
                save_col,cancel_col,_=st.columns([1,1,3])
                save=save_col.button(
                    "Save changes",use_container_width=True,
                    key=f"save_sample_{chosen}")
                cancel=cancel_col.button(
                    "Cancel",use_container_width=True,
                    key=f"cancel_sample_{chosen}")
            if cancel:
                st.session_state["active_record_action"]=None
                st.rerun()
            if save:
                with db() as c:
                    c.execute("""UPDATE samples SET collection_date=?,mouse_id=?,organ_id=?,fixative_id=?,
                                  notes=?,updated_at=CURRENT_TIMESTAMP WHERE sample_id=?""",
                              (edited_date.isoformat(),edited_mouse,
                               organ_labels[edited_organ],fixative_labels[edited_fixative],
                               edited_notes.strip(),chosen))
                    log(c,"UPDATE","sample",chosen,
                        f"mouse={edited_mouse}; study={dict(mice)[edited_mouse]}; "
                        f"organ={edited_organ}; fixative={edited_fixative}")
                st.session_state["active_record_action"]=None
                st.success("Sample updated.")
                st.rerun()

ts,tm,to,tf=t_studies,t_mice,t_organs,t_fixatives
with ts:
    mode=st.segmented_control(
        "View",["Search","Add"],default=None,key="studies_mode",
        on_change=clear_record_selections,label_visibility="collapsed",
        width="stretch")
    if mode=="Add":
        if st.session_state.pop("reset_new_study_form",False):
            clear_combination_editor("new_study_combinations")
            for key in ("new_study_id","new_study_name","new_study_description"):
                st.session_state.pop(key,None)
        study_organs=options("organs","organ_id","organ_name")
        study_fixatives=options("fixatives","fixative_id","fixative_name")
        organ_ids={label:ident for ident,label in study_organs}
        fixative_ids={label:ident for ident,label in study_fixatives}
        with st.container(border=True):
            a,b=st.columns(2)
            sid=a.text_input("Study ID *",key="new_study_id")
            sname=b.text_input("Study name *",key="new_study_name")
            desc=st.text_area("Description",key="new_study_description")
            st.caption("Optional standard organ/fixative combinations for this study.")
            defaults=combination_editor(
                "Standard organ/fixative combinations",[],
                list(organ_ids),list(fixative_ids),"new_study_combinations")
            save=st.button(
                "Submit study",type="primary",use_container_width=True,
                key="submit_new_study")
        if save:
            try:
                if not sid.strip() or not sname.strip(): raise ValueError("Study ID and name are required.")
                combinations=combination_ids(defaults,organ_ids,fixative_ids)
                with db() as c:
                    c.execute("INSERT INTO studies(study_id,study_name,description) VALUES(?,?,?)",(sid.strip(),sname.strip(),desc.strip()))
                    replace_study_combinations(c,sid.strip(),combinations)
                    log(c,"CREATE","study",sid,sname)
                st.success("Study added.")
                st.session_state["reset_new_study_form"]=True
                st.rerun()
            except sqlite3.IntegrityError: st.error("Study ID already exists.")
            except Exception as e: st.error(str(e))
    study_frame=df("""SELECT s.study_id AS 'Study ID',s.study_name AS 'Study Name',
                      s.description AS Description,
                      COALESCE((
                        SELECT group_concat(combination,'; ')
                        FROM (
                          SELECT o.organ_name || ' / ' || fx.fixative_name AS combination
                          FROM study_sample_defaults d
                          JOIN organs o ON o.organ_id=d.organ_id
                          JOIN fixatives fx ON fx.fixative_id=d.fixative_id
                          WHERE d.study_id=s.study_id
                          ORDER BY o.organ_name,fx.fixative_name)
                      ),'') AS 'Standard organ / fixative'
                      FROM studies s ORDER BY s.study_id ASC""")
    study_frame=category_search_controls(
        study_frame,"studies",[
            ("Study ID","Study ID","study_id"),
            ("Study Name","Study Name","study_name")],
        ["Study ID","Study Name","Description","Standard organ / fixative"],
        show_search=mode=="Search")
    st.caption(
        f"{len(study_frame)} matching studies. Select one row to edit or multiple rows to delete.")
    selected_rows=native_table(study_frame,"manage_studies")
    selected=selected_rows.iloc[0] if len(selected_rows)==1 else None
    selected_ids=selected_rows["Study ID"].tolist()
    action=record_action_buttons("study",selected_ids)
    if action=="delete":
        delete_confirmation_dialog(
            "study",selected_ids,
            f"Permanently delete {len(selected_ids)} selected study record(s)? This cannot be undone. "
            "Deletion is blocked if any selected study has mice.",
            lambda:delete_category_records(
                "studies","study_id",selected_ids,"study",
                "Cannot delete: some selected studies are referenced by mice."))
    if selected is not None and action=="edit":
        study_id=selected["Study ID"]
        study_organs=options("organs","organ_id","organ_name")
        study_fixatives=options("fixatives","fixative_id","fixative_name")
        organ_ids={label:ident for ident,label in study_organs}
        fixative_ids={label:ident for ident,label in study_fixatives}
        existing_combinations=study_combinations(study_id)
        combination_key=f"edit_study_combinations_{study_id}"
        with st.container(border=True):
            new_study_id=st.text_input(
                "Study ID *",study_id,disabled=True,
                key=f"edit_study_id_{study_id}")
            new_study_name=st.text_input("Study name *",selected["Study Name"],
                                         key=f"edit_study_name_{study_id}")
            new_description=st.text_area("Description",selected["Description"] or "",
                                         key=f"edit_study_description_{study_id}")
            st.caption("Edit the standard organ/fixative combinations for this study.")
            defaults=combination_editor(
                "Standard organ/fixative combinations",existing_combinations,
                list(organ_ids),list(fixative_ids),combination_key)
            save_col,cancel_col,_=st.columns([1,1,3])
            save=save_col.button(
                "Save study",use_container_width=True,
                key=f"save_study_{study_id}")
            cancel=cancel_col.button(
                "Cancel",use_container_width=True,
                key=f"cancel_study_{study_id}")
        if cancel:
            clear_combination_editor(combination_key)
            st.session_state["active_record_action"]=None
            st.rerun()
        if save:
            if not new_study_id.strip() or not new_study_name.strip():
                st.error("Study ID and name are required.")
            else:
                try:
                    combinations=combination_ids(defaults,organ_ids,fixative_ids)
                    with db() as c:
                        c.execute("UPDATE studies SET study_id=?,study_name=?,description=? WHERE study_id=?",
                                  (new_study_id.strip(),new_study_name.strip(),
                                   new_description.strip(),study_id))
                        replace_study_combinations(
                            c,new_study_id.strip(),combinations)
                        log(c,"UPDATE","study",study_id,
                            f"study_id={new_study_id.strip()}; study_name={new_study_name.strip()}")
                    clear_combination_editor(combination_key)
                    st.session_state["active_record_action"]=None
                    st.success("Study updated.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Study ID already exists.")
with tm:
    mode=st.segmented_control(
        "View",["Search","Add"],default=None,key="mice_mode",
        on_change=clear_record_selections,label_visibility="collapsed",
        width="stretch")
    studies=options("studies","study_id","study_id")
    if not studies: st.info("Add a study first.")
    else:
        if mode=="Add":
            with st.form("new_mouse",clear_on_submit=True):
                a,b=st.columns(2)
                mid=a.text_input("Mouse ID *"); study=b.selectbox("Study *",[x[1] for x in studies])
                strain=a.text_input("Strain / group")
                naive=b.checkbox("Naive")
                note=a.text_area("Notes")
                save=st.form_submit_button(
                    "Submit mouse",type="primary",use_container_width=True)
            if save:
                try:
                    if not mid.strip(): raise ValueError("Mouse ID is required.")
                    with db() as c:
                        c.execute("INSERT INTO mice(mouse_id,study_id,strain_group,notes,naive) VALUES(?,?,?,?,?)",
                                  (mid.strip(),study,strain,note,int(naive)))
                        log(c,"CREATE","mouse",f"{study} — {mid.strip()}",
                            f"mouse_id={mid.strip()}; study={study}")
                    st.success(f"Mouse linked to {study}."); st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Mouse ID already exists or the study is invalid.")
                except Exception as e: st.error(str(e))
    mouse_frame=df("""SELECT m.mouse_id AS 'Mouse ID',m.study_id AS 'Study ID',
                      s.study_name AS 'Study Name',m.strain_group AS 'Strain / Group',
                      CASE m.naive WHEN 1 THEN 'T' ELSE 'F' END AS 'Naive',m.notes AS Notes
                      FROM mice m JOIN studies s ON s.study_id=m.study_id
                      ORDER BY m.mouse_id ASC""")
    mouse_frame=category_search_controls(
        mouse_frame,"mice",
        [
            ("Mouse ID","Mouse ID","mouse_id"),
            ("Study ID","Study ID","study_id"),
            ("Study Name","Study Name","study_name"),
            ("Strain / Group","Strain / Group","strain_group"),
            ("Naive","Naive","naive")],
        ["Mouse ID","Study ID","Study Name","Strain / Group","Naive","Notes"],
        show_search=mode=="Search")
    st.caption(
        f"{len(mouse_frame)} matching mice. Select one row to edit or multiple rows to delete.")
    selected_rows=native_table(mouse_frame,"manage_mice")
    selected=selected_rows.iloc[0] if len(selected_rows)==1 else None
    selected_ids=selected_rows["Mouse ID"].tolist()
    action=record_action_buttons("mouse",selected_ids)
    if action=="delete":
        delete_confirmation_dialog(
            "mouse",selected_ids,
            f"Permanently delete {len(selected_ids)} selected mouse record(s)? This cannot be undone. "
            "Deletion is blocked if any selected mouse has samples.",
            lambda:delete_category_records(
                "mice","mouse_id",selected_ids,"mouse",
                "Cannot delete: some selected mice are referenced by samples."))
    if selected is not None and action=="edit":
        mouse_id=selected["Mouse ID"]
        study_id=selected["Study ID"]
        study_choices=[x[1] for x in options("studies","study_id","study_id")]
        with st.form(f"edit_mouse_{mouse_id}"):
            new_mouse_id=st.text_input(
                "Mouse ID *",mouse_id,key=f"edit_mouse_id_{mouse_id}")
            new_study=st.selectbox("Study *",study_choices,
                                   index=study_choices.index(study_id),
                                   key=f"edit_mouse_study_{mouse_id}")
            new_strain=st.text_input("Strain / group",selected["Strain / Group"] or "",
                                     key=f"edit_mouse_strain_{mouse_id}")
            new_naive=st.checkbox("Naive",selected["Naive"]=="T",
                                  key=f"edit_mouse_naive_{mouse_id}")
            new_notes=st.text_area("Notes",selected["Notes"] or "",
                                   key=f"edit_mouse_notes_{mouse_id}")
            save_col,cancel_col,_=st.columns([1,1,3])
            save=save_col.form_submit_button("Save mouse",use_container_width=True)
            cancel=cancel_col.form_submit_button("Cancel",use_container_width=True)
        if cancel:
            st.session_state["active_record_action"]=None
            st.rerun()
        if save:
            if not new_mouse_id.strip():
                st.error("Mouse ID is required.")
            else:
                try:
                    with db() as c:
                        c.execute("""UPDATE mice SET mouse_id=?,study_id=?,strain_group=?,notes=?,naive=?
                                     WHERE mouse_id=?""",
                                  (new_mouse_id.strip(),new_study,new_strain.strip(),
                                   new_notes.strip(),int(new_naive),mouse_id))
                        log(c,"UPDATE","mouse",mouse_id,
                            f"mouse_id={new_mouse_id.strip()}; study={new_study}")
                    st.session_state["active_record_action"]=None
                    st.success("Mouse updated.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Mouse ID already exists or the study is invalid.")
with to:
    mode=st.segmented_control(
        "View",["Search","Add"],default=None,key="organs_mode",
        on_change=clear_record_selections,label_visibility="collapsed",
        width="stretch")
    if mode=="Add":
        with st.form("new_organ",clear_on_submit=True):
            name=st.text_input("Organ name *"); detail=st.text_input("Anatomical detail"); note=st.text_area("Notes")
            save=st.form_submit_button(
                "Submit organ",type="primary",use_container_width=True)
        if save:
            try:
                if not name.strip(): raise ValueError("Organ name is required.")
                with db() as c:
                    c.execute("INSERT INTO organs(organ_name,detail,notes) VALUES(?,?,?)",(name.strip(),detail,note))
                    log(c,"CREATE","organ",name,detail)
                st.success("Organ added."); st.rerun()
            except sqlite3.IntegrityError: st.error("Organ already exists.")
            except Exception as e: st.error(str(e))
    odf=df("""SELECT organ_id AS 'Organ ID',organ_name AS Organ,detail AS Detail,
               notes AS Notes FROM organs ORDER BY organ_id ASC""")
    odf=category_search_controls(
        odf,"organs",[
            ("Organ ID","Organ ID","organ_id"),
            ("Organ","Organ","organ_name"),
            ("Detail","Detail","detail")],
        ["Organ ID","Organ","Detail","Notes"],show_search=mode=="Search")
    st.caption(
        f"{len(odf)} matching organs. Select one row to edit or multiple rows to delete.")
    selected_rows=native_table(odf,"manage_organs")
    selected=selected_rows.iloc[0] if len(selected_rows)==1 else None
    selected_ids=[int(value) for value in selected_rows["Organ ID"].tolist()]
    action=record_action_buttons("organ",selected_ids)
    if action=="delete":
        delete_confirmation_dialog(
            "organ",selected_ids,
            f"Permanently delete {len(selected_ids)} selected organ record(s)? This cannot be undone. "
            "Deletion is blocked if any selected organ has samples.",
            lambda:delete_category_records(
                "organs","organ_id",selected_ids,"organ",
                "Cannot delete: some selected organs are referenced by samples."))
    if selected is not None and action=="edit":
        organ_id=int(selected["Organ ID"])
        with st.form(f"edit_organ_{organ_id}"):
            new_name=st.text_input("Organ name *",selected["Organ"],
                                   key=f"edit_organ_name_{organ_id}")
            new_detail=st.text_input("Anatomical detail",selected["Detail"] or "",
                                     key=f"edit_organ_detail_{organ_id}")
            new_notes=st.text_area("Notes",selected["Notes"] or "",
                                   key=f"edit_organ_notes_{organ_id}")
            save_col,cancel_col,_=st.columns([1,1,3])
            save=save_col.form_submit_button("Save organ",use_container_width=True)
            cancel=cancel_col.form_submit_button("Cancel",use_container_width=True)
        if cancel:
            st.session_state["active_record_action"]=None
            st.rerun()
        if save:
            if not new_name.strip():
                st.error("Organ name is required.")
            else:
                try:
                    with db() as c:
                        c.execute("UPDATE organs SET organ_name=?,detail=?,notes=? WHERE organ_id=?",
                                  (new_name.strip(),new_detail.strip(),new_notes.strip(),organ_id))
                        log(c,"UPDATE","organ",organ_id,
                            f"organ_name={new_name.strip()}; detail={new_detail.strip()}")
                    st.session_state["active_record_action"]=None
                    st.success("Organ updated.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Organ already exists.")
with tf:
    mode=st.segmented_control(
        "View",["Search","Add"],default=None,key="fixatives_mode",
        on_change=clear_record_selections,label_visibility="collapsed",
        width="stretch")
    if mode=="Add":
        with st.form("new_fix",clear_on_submit=True):
            name=st.text_input("Fixative name *"); formulation=st.text_input("Concentration / formulation"); note=st.text_area("Notes")
            save=st.form_submit_button(
                "Submit fixative",type="primary",use_container_width=True)
        if save:
            try:
                if not name.strip(): raise ValueError("Fixative name is required.")
                with db() as c:
                    c.execute("INSERT INTO fixatives(fixative_name,formulation,notes) VALUES(?,?,?)",(name.strip(),formulation,note))
                    log(c,"CREATE","fixative",name,formulation)
                st.success("Fixative added."); st.rerun()
            except sqlite3.IntegrityError: st.error("Fixative already exists.")
            except Exception as e: st.error(str(e))
    fdf=df("""SELECT fixative_id AS 'Fixative ID',fixative_name AS Fixative,
               formulation AS Formulation,notes AS Notes FROM fixatives
               ORDER BY fixative_id ASC""")
    fdf=category_search_controls(
        fdf,"fixatives",[
            ("Fixative ID","Fixative ID","fixative_id"),
            ("Fixative","Fixative","fixative_name"),
            ("Formulation","Formulation","formulation")],
        ["Fixative ID","Fixative","Formulation","Notes"],show_search=mode=="Search")
    st.caption(
        f"{len(fdf)} matching fixatives. Select one row to edit or multiple rows to delete.")
    selected_rows=native_table(fdf,"manage_fixatives")
    selected=selected_rows.iloc[0] if len(selected_rows)==1 else None
    selected_ids=[int(value) for value in selected_rows["Fixative ID"].tolist()]
    action=record_action_buttons("fixative",selected_ids)
    if action=="delete":
        delete_confirmation_dialog(
            "fixative",selected_ids,
            f"Permanently delete {len(selected_ids)} selected fixative record(s)? This cannot be undone. "
            "Deletion is blocked if any selected fixative has samples.",
            lambda:delete_category_records(
                "fixatives","fixative_id",selected_ids,"fixative",
                "Cannot delete: some selected fixatives are referenced by samples."))
    if selected is not None and action=="edit":
        fixative_id=int(selected["Fixative ID"])
        with st.form(f"edit_fixative_{fixative_id}"):
            new_name=st.text_input("Fixative name *",selected["Fixative"],
                                   key=f"edit_fixative_name_{fixative_id}")
            new_formulation=st.text_input("Concentration / formulation",
                                          selected["Formulation"] or "",
                                          key=f"edit_fixative_formulation_{fixative_id}")
            new_notes=st.text_area("Notes",selected["Notes"] or "",
                                   key=f"edit_fixative_notes_{fixative_id}")
            save_col,cancel_col,_=st.columns([1,1,3])
            save=save_col.form_submit_button("Save fixative",use_container_width=True)
            cancel=cancel_col.form_submit_button("Cancel",use_container_width=True)
        if cancel:
            st.session_state["active_record_action"]=None
            st.rerun()
        if save:
            if not new_name.strip():
                st.error("Fixative name is required.")
            else:
                try:
                    with db() as c:
                        c.execute("UPDATE fixatives SET fixative_name=?,formulation=?,notes=? WHERE fixative_id=?",
                                  (new_name.strip(),new_formulation.strip(),new_notes.strip(),fixative_id))
                        log(c,"UPDATE","fixative",fixative_id,
                            f"fixative_name={new_name.strip()}; formulation={new_formulation.strip()}")
                    st.session_state["active_record_action"]=None
                    st.success("Fixative updated.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Fixative already exists.")

with t_admin:
    admin_view=st.segmented_control(
        "Admin",["Audit Log","Backups"],default="Audit Log",key="admin_view",
        label_visibility="collapsed",width="stretch")
    if admin_view=="Audit Log":
        audit_frame=df("""SELECT event_time AS Timestamp,action AS Action,
                          entity_type AS Type,entity_id AS ID,details AS Details
                          FROM audit_log ORDER BY event_time DESC,audit_id DESC LIMIT 1000""")
        native_table(audit_frame,"audit_log",selectable=False)
    else:
        st.session_state.setdefault("backup_name_version",0)
        name_version=st.session_state["backup_name_version"]
        name_key=f"backup_database_name_{name_version}"
        with st.form("create_database_backup_form"):
            backup_directory=st.text_input(
                "Path",value=str(BACKUPS.resolve()),key="backup_directory")
            database_name=st.text_input(
                "Database name",
                value=f"biological_samples_{datetime.now():%Y%m%d_%H%M%S}.db",
                key=name_key)
            create=st.form_submit_button(
                "Create Backup",type="primary",use_container_width=True)
        if create:
            st.session_state.pop("backup_created_name",None)
            try:
                if not backup_directory.strip():
                    raise ValueError("Backup path is required.")
                if not database_name.strip():
                    raise ValueError("Database name is required.")
                if Path(database_name).name!=database_name:
                    raise ValueError("Database name must be a file name, not a path.")
                directory=Path(backup_directory).expanduser()
                if not directory.is_absolute():
                    directory=BASE/directory
                directory.mkdir(parents=True,exist_ok=True)
                backup_path=(directory/database_name).resolve()
                if backup_path==DB.resolve():
                    raise ValueError("The backup cannot overwrite the active database.")
                if backup_path.exists():
                    raise FileExistsError(f"A file already exists at {backup_path}.")
                with sqlite3.connect(DB) as source,sqlite3.connect(backup_path) as target:
                    source.backup(target)
                st.session_state["backup_created_name"]=backup_path.name
                st.session_state["backup_name_version"]=name_version+1
            except (OSError,sqlite3.Error,ValueError) as error:
                st.error(f"Could not create database backup: {error}")
        backup_name=st.session_state.get("backup_created_name")
        if backup_name:
            st.success(f"Backup created: {backup_name}")

st.divider()
st.caption("Single-user local starter application. Database: biological_samples.db. Keep backups. Not validated for GLP/GMP/21 CFR Part 11.")
