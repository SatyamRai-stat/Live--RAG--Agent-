import psycopg

from src.config import DB_URI

# CHANGE: this file holds the long-term memory code that used to live in agent.py.
# WHY: agent.py mixed three jobs (memory, the graph, the chat loop), so you could not
#      test one part without loading all of them. With memory in its own file, a test can do
#          from src.agents.memory import save_fact
#      and test just that, without loading the LLM or Gmail.
#      The code below is the same as before; only its location changed.

MAX_FACTS = 20
MAX_FACT_LENGTH = 200


# LONG-TERM MEMORY: facts stored in a PostgreSQL table
def connect_facts():
    conn = psycopg.connect(DB_URI)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS user_facts ("
        "id SERIAL PRIMARY KEY, "
        "fact TEXT UNIQUE NOT NULL, "
        "created_at TIMESTAMPTZ DEFAULT now())"
    )
    return conn


def load_facts():
    """Returns a list of (id, fact). Returns [] if the database has a problem."""
    try:
        with connect_facts() as conn:
            return conn.execute("SELECT id, fact FROM user_facts ORDER BY id").fetchall()
    except psycopg.Error as e:
        print(f"[memory error] {str(e)[:150]}")
        return []


def save_fact(fact):
    fact = " ".join(fact.split())  # removes newlines, tabs and extra spaces
    if not fact:
        return "Nothing to save. Write: remember: your fact"
    if len(fact) > MAX_FACT_LENGTH:
        return f"Too long ({len(fact)} characters). Keep it under {MAX_FACT_LENGTH}."
    try:
        with connect_facts() as conn:
            count = conn.execute("SELECT COUNT(*) FROM user_facts").fetchone()[0]
            if count >= MAX_FACTS:
                return f"Memory is full ({MAX_FACTS} facts). Use 'forget <id>' first."
            cursor = conn.execute(
                "INSERT INTO user_facts (fact) VALUES (%s) ON CONFLICT (fact) DO NOTHING",
                (fact,),
            )
            added = cursor.rowcount
    except psycopg.Error as e:
        return f"Memory error: {str(e)[:150]}"
    return "Saved." if added == 1 else "Already saved."


def forget_fact(fact_id):
    try:
        with connect_facts() as conn:
            cursor = conn.execute("DELETE FROM user_facts WHERE id = %s", (fact_id,))
            deleted = cursor.rowcount
    except psycopg.Error as e:
        return f"Memory error: {str(e)[:150]}"
    return "Deleted." if deleted == 1 else f"No fact with id {fact_id}."
