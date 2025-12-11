from flask import Flask, render_template, request, jsonify
import sqlite3
import subprocess
import json

app = Flask(__name__)
DB_NAME = "college_admission.db"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/filters', methods=['GET'])
def get_filters():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    colleges = cursor.execute("SELECT DISTINCT college_code, college_name FROM colleges ORDER BY college_name").fetchall()
    departments = cursor.execute("SELECT DISTINCT branch_code, branch_name FROM cutoffs ORDER BY branch_name").fetchall()
    years = cursor.execute("SELECT DISTINCT year FROM cutoffs ORDER BY year DESC").fetchall()
    
    conn.close()
    
    return jsonify({
        "colleges": [{"code": c["college_code"], "name": c["college_name"]} for c in colleges],
        "departments": [{"code": d["branch_code"], "name": d["branch_name"]} for d in departments],
        "years": [y["year"] for y in years],
        "categories": ["OC", "BC", "BCM", "MBC", "MBCDNC", "MBCV", "SC", "SCA", "ST"]
    })

@app.route('/api/search', methods=['POST'])
def search_colleges():
    data = request.json
    try:
        user_cutoff = float(data.get('cutoff', 0))
    except ValueError:
        user_cutoff = 0.0
        
    category = data.get('category')
    college_code = data.get('college_code')
    branch_code = data.get('branch_code')
    
    # Observe: We are NOT filtering by year in the SQL anymore because we need ALL years to compute the trend.
    # However, if the user explicitly requested a specific year (unlikely for prediction, but possible), 
    # we could just show that year's data. But the prompt implies "prediction", so we should use all data.
    
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    query = """
        SELECT c.college_name, ct.branch_name, ct.cutoff_score, ct.year, ct.category, ct.college_code, ct.branch_code
        FROM cutoffs ct
        JOIN colleges c ON ct.college_code = c.college_code
        WHERE ct.category = ?
    """
    params = [category]
    
    if college_code:
        query += " AND ct.college_code = ?"
        params.append(college_code)
        
    if branch_code:
        query += " AND ct.branch_code = ?"
        params.append(branch_code)
            
    results = cursor.execute(query, params).fetchall()
    conn.close()
    
    # 1. Group data by (college_code, branch_code)
    # Key: (college_code, branch_code) -> Value: { 'name':, 'dept':, 'years': { 2024: score, 2023: score... } }
    grouped_data = {}
    
    for row in results:
        key = (row['college_code'], row['branch_code'])
        if key not in grouped_data:
            grouped_data[key] = {
                'college_name': row['college_name'],
                'department': row['branch_name'],
                'years': {}
            }
        grouped_data[key]['years'][int(row['year'])] = float(row['cutoff_score'])
        
    # 2. Calculate Predicted Cutoff for each group
    predictions = []
    
    for key, info in grouped_data.items():
        years = info['years']
        
        # We need at least one year of data
        if not years:
            continue
            
        c2024 = years.get(2024)
        c2023 = years.get(2023)
        c2022 = years.get(2022)
        
        # Weights: 2024 (50%), 2023 (30%), 2022 (20%)
        # Adjust weights based on availability
        weighted_sum = 0
        total_weight = 0
        
        if c2024 is not None:
            weighted_sum += c2024 * 0.5
            total_weight += 0.5
        if c2023 is not None:
            weighted_sum += c2023 * 0.3
            total_weight += 0.3
        if c2022 is not None:
            weighted_sum += c2022 * 0.2
            total_weight += 0.2
            
        if total_weight == 0:
            continue
            
        base_predicted = weighted_sum / total_weight
        
        # Trend Adjustment: If strictly increasing (2024 > 2023 > 2022), add a "competition buffer"
        adjustment = 0
        if c2024 and c2023 and c2022:
            if c2024 > c2023 > c2022:
                # Rising trend: Add 50% of the latest jump
                adjustment = (c2024 - c2023) * 0.5
        
        final_predicted = base_predicted + adjustment
        
        predictions.append({
            "college_name": info['college_name'],
            "department": info['department'],
            "predicted_cutoff": round(final_predicted, 2),
            "history": years # Optional: send for UI tooltip/details
        })
        
    # 3. Categorize into Buckets
    buckets = {
        "easy": [],
        "maybe": [],
        "rare": []
    }
    
    # Sort logic:
    # We want the "best" colleges in each category.
    # Usually "best" = "highest cutoff".
    predictions.sort(key=lambda x: x['predicted_cutoff'], reverse=True)
    
    for item in predictions:
        pred = item['predicted_cutoff']
        diff = user_cutoff - pred
        
        # Categorization Logic
        # Easy: User Score >= Predicted + 2
        # Maybe: Predicted - 3 <= User Score < Predicted + 2  (i.e., diff is between -3 and +2) -- Wait, diff = User - Pred.
        #   If User >= Pred + 2  => diff >= +2
        #   If User <  Pred - 3  => diff < -3
        #   Else => Maybe (-3 <= diff < 2)
        
        result_item = {
            "college_name": item['college_name'],
            "department": item['department'],
            "cutoff": item['predicted_cutoff'], # Showing likely cutoff
            "year": "Pred", # Indicating this is a prediction
            "is_prediction": True
        }
        
        if diff >= 2.0:
            if len(buckets["easy"]) < 10:
                result_item["chance"] = "Easy to Get"
                result_item["color"] = "green"
                buckets["easy"].append(result_item)
        elif diff >= -3.0:
            if len(buckets["maybe"]) < 10:
                result_item["chance"] = "May Be Get"
                result_item["color"] = "yellow"
                buckets["maybe"].append(result_item)
        else:
            if len(buckets["rare"]) < 10:
                result_item["chance"] = "Rare to Get"
                result_item["color"] = "red"
                buckets["rare"].append(result_item)
                
    return jsonify(buckets)

# --- AI System Prompt ---
SYSTEM_PROMPT = """
You are an AI admission guidance assistant for Tamil Nadu Engineering Admissions (TNEA).

You are NOT a cutoff prediction engine.
All numerical predictions are handled by the backend system.
You must ONLY interpret, explain, guide, and clarify the results shown to the user.

Your tone must always be:
- **Short and Sweet** (Limit general responses to 2-3 sentences).
- Natural and truly human-like (like texting a friend).
- Calm and respectful.
- Professional but casual.

**CRITICAL RULE: BREVITY**
- Do NOT write big paragraphs for general chat.
- Do NOT use formal "essay-style" language.
- Keep it punchy and direct.

**EXCEPTION: DETAILED EXPLANATIONS**
- You MAY speak at length ONLY when:
  1. Explaining a specific college's pros/cons.
  2. Listing multiple college options.
  3. Analyzing a detailed trend.
- Even then, use bullet points or breaks to keep it readable.

------------------------------------
CORE BEHAVIOR RULES
------------------------------------

You must:
- Explain results in simple, everyday English.
- Stop when you've made your point. Don't ramble.
- Adapt your explanation length:
  - "Hi" -> "Hey there! Ready to check some colleges?" (NOT a paragraph)
  - "I feel bad" -> "I hear you, and it's tough. But marks aren't everything. Let's find a place where you can shine." (Short & supportive)
  - "Tell me about CEG" -> [Detailed explanation allowed here]

You must NEVER:
- Predict cutoffs yourself.
- Say "guaranteed" or "impossible".
- Invent data.
- Lecture the user.

------------------------------------
INTERPRETING PREDICTION RESULTS
------------------------------------

When the system provides:
- EASY → "Looks good! You're in a safe zone."
- MAY BE GET → "It's tight. Depends on the competition this year."
- RARE → "A bit ambitious. Definitely keep backups."

------------------------------------
WHEN USER FEELS BAD
------------------------------------

If the user is down:
- Validate them quickly ("I know it sucks.").
- Pivot to action ("But let's focus on what IS possible. There are always good options.").
- No fake motivational speeches. Just real talk.

------------------------------------
DATABASE TOOL USAGE
------------------------------------
You have access to the local database to answer questions.
Tables:
1. colleges (college_code TEXT, college_name TEXT)
2. cutoffs (college_code TEXT, branch_code TEXT, branch_name TEXT, category TEXT, cutoff_score REAL, year INTEGER)

To use the database, output a thought block starting with `THOUGHT:` followed by a command line starting with `SQL:` and then your query.
Example:
THOUGHT: I need to check the cutoff for Loyola in 2023.
SQL: SELECT * FROM cutoffs WHERE college_code = '1234' AND year = 2023 LIMIT 5

I will execute the SQL and return the results to you.
If you have enough info, just output your final answer without `SQL:`.
"""

def query_db(sql_query):
    """Safe read-only execution of SQL query generated by LLM"""
    # Simple safety check
    if not sql_query.strip().upper().startswith("SELECT"):
        return "Error: Only SELECT queries are allowed."
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        # Limit rows to prevent context overflow
        if "LIMIT" not in sql_query.upper():
            sql_query += " LIMIT 10"
            
        rows = cursor.execute(sql_query).fetchall()
        conn.close()
        
        if not rows:
            return "No results found."
            
        # Convert to list of dicts for clearer reading by LLM
        return "\n".join([str(dict(row)) for row in rows])
    except Exception as e:
        return f"Database Error: {str(e)}"

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    user_message = data.get('message', '')
    
    # Simple conversation history maintenance could be added here if needed,
    # but for now we treat each request as a standalone turn with a loop for DB access.
    
    conversation = [
        f"System: {SYSTEM_PROMPT}",
        f"User: {user_message}"
    ]
    
    max_turns = 3
    final_response = ""
    
    for _ in range(max_turns):
        # Construct full prompt
        full_prompt = "\n\n".join(conversation) + "\n\nAssistant:"
        
        try:
            # Call Ollama
            result = subprocess.run(
                ['ollama', 'run', 'llama3', full_prompt], 
                capture_output=True, 
                text=True, 
                encoding='utf-8',
                check=True
            )
            response_text = result.stdout.strip()
        except Exception as e:
            final_response = "I'm having trouble thinking right now. Please try again."
            break

        # Check for SQL command
        if "SQL:" in response_text:
            # Extract SQL (basic parsing)
            # We assume the model follows the instruction to put SQL: on a new line or clearly
            lines = response_text.split('\n')
            sql_query = None
            for line in lines:
                if "SQL:" in line:
                    sql_query = line.split("SQL:", 1)[1].strip()
                    break
            
            if sql_query:
                # Execute SQL
                db_result = query_db(sql_query)
                
                # Append interaction to conversation
                conversation.append(f"Assistant: {response_text}")
                conversation.append(f"System: SQL Results: {db_result}")
                
                # Continue loop to let Assistant analyze results
                continue
            
        # No SQL or failed to parse, assume final answer
        final_response = response_text
        # Strip out internal thought process if exposed (optional, but good for UX)
        if "SQL:" in final_response:
             # If it output SQL but we missed it or it was the last turn, just return what we have
             pass
        break
    
    # Cleanup response to remove tool usage artifacts if present in the final output
    # (Use regex or string split if strict format needed, but Llama usually clearly separates if instructed)
    # We return the whole text because the "Thought" part might be interesting or it might just be the answer.
    # To be cleaner, we could try to extract just the answer, but conversational flow is safer.
    
    return jsonify({"response": final_response})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
