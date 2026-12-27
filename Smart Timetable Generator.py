import json, random
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Smart Timetable Generator</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: Verdana, sans-serif; background: #F1F5F0; color: #1F2937; }
  header { background: #1F2937; color: #fff; text-align: center; padding: 24px; border-bottom: 8px solid #A3E635; }
  main { max-width: 1000px; margin: auto; padding: 16px; }
  .card { background: #fff; border-radius: 12px; padding: 18px; margin-bottom: 16px; border: 2px solid #D9E2D3; }
  label { display: block; margin-bottom: 10px; }
  textarea, input { width: 100%; padding: 10px; margin-top: 4px; border: 1px solid #9CA3AF; border-radius: 8px; font: inherit; }
  button { background: #A3E635; color: #1F2937; font-weight: bold; border: 0; border-radius: 8px; padding: 11px 18px; margin-right: 6px; cursor: pointer; }
  .scroll { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th { background: #1F2937; color: #A3E635; }
  th, td { border: 1px solid #D1D5DB; padding: 10px; text-align: center; min-width: 110px; }
  td.busy { background: #ECFCCB; }
  #msg { color: #B91C1C; font-weight: bold; min-height: 22px; }
  footer { text-align: center; padding: 18px; }
  @media print { .no-print, header { display: none; } }
</style>
</head>
<body>
<header><h1>Smart Timetable Generator</h1>A weekly schedule with no teacher, class or room clashes.</header>
<main>
  <div class="card no-print">
    <label>Courses (one per line: Course, Teacher, Section, Classes per week)
      <textarea id="courses" rows="8">Machine Learning, Dr. Ali, MS-AI, 3
Deep Learning, Dr. Sara, MS-AI, 2
Research Methods, Dr. Ahmed, MS-AI, 2
Python, Dr. Ali, BS-AI, 3
Databases, Dr. Sara, BS-AI, 3
Statistics, Dr. Ahmed, BS-AI, 2</textarea></label>
    <label>Rooms (comma separated)<input id="rooms" value="Room 1, Room 2"></label>
    <label>Days<input id="days" value="Monday, Tuesday, Wednesday, Thursday, Friday"></label>
    <label>Time slots<input id="slots" value="9:00, 10:00, 11:00, 12:00, 2:00"></label>
    <button onclick="generate()">Generate timetable</button>
    <button onclick="csv()">Download CSV</button>
    <button onclick="window.print()">Print</button>
    <div id="msg" role="status"></div>
  </div>
  <div id="out"></div>
</main>
<footer>M.Shaheryar, Creator of App</footer>
<script>
let result = null;
const $ = id => document.getElementById(id);
const esc = t => String(t).replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");

async function generate() {
  result = null;
  $("out").innerHTML = "";
  $("msg").textContent = "";
  const body = {};
  for (const k of ["courses", "rooms", "days", "slots"]) body[k] = $(k).value;
  const res = await fetch("/generate", { method: "POST",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (data.error) { $("msg").textContent = data.error; return; }
  result = data;
  const sections = [...new Set(data.lessons.map(l => l.section))];
  $("out").innerHTML = sections.map(sec => `<div class="card"><h2>${esc(sec)}</h2><div class="scroll"><table>
    <tr><th>Time</th>${data.days.map(d => `<th>${esc(d)}</th>`).join("")}</tr>
    ${data.slots.map((slot, s) => `<tr><th>${esc(slot)}</th>${data.days.map((day, d) => {
      const l = data.lessons.find(x => x.section === sec && x.day === d && x.slot === s);
      return l ? `<td class="busy"><b>${esc(l.course)}</b><br>${esc(l.teacher)}<br>${esc(l.room)}</td>` : "<td></td>";
    }).join("")}</tr>`).join("")}</table></div></div>`).join("");
}
function csv() {
  if (!result) { $("msg").textContent = "Generate a timetable first"; return; }
  const cell = t => '"' + String(t).replace(/^([=+@-])/, "'$1").replace(/"/g, '""') + '"';
  const rows = [["Section", "Day", "Time", "Course", "Teacher", "Room"]].concat(result.lessons.map(l =>
    [l.section, result.days[l.day], result.slots[l.slot], l.course, l.teacher, l.room]));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([rows.map(r => r.map(cell).join(",")).join("\\n")], { type: "text/csv" }));
  a.download = "timetable.csv";
  a.click();
}
</script>
</body>
</html>"""


def split(text):
    items = [x.strip() for x in text.split(",") if x.strip()]
    return list(dict.fromkeys(items))


def generate(data):
    rooms, days, slots = (split(data[k]) for k in ("rooms", "days", "slots"))
    if not (1 <= len(rooms) <= 30 and 1 <= len(days) <= 7 and 1 <= len(slots) <= 12):
        raise ValueError("Enter 1-30 rooms, 1-7 days and 1-12 time slots")
    lessons = []
    for number, line in enumerate(data["courses"].splitlines(), 1):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 4 or not all(parts) or not parts[3].isdigit() or not 1 <= int(parts[3]) <= 20:
            raise ValueError(f"Line {number}: write Course, Teacher, Section, Classes (1-20)")
        course, teacher, section, count = parts
        lessons += [{"course": course, "teacher": teacher, "section": section}] * int(count)
        if len(lessons) > 300:
            raise ValueError("Too many classes (maximum 300 per week)")
    if not lessons:
        raise ValueError("Add at least one course")

    week = len(days) * len(slots)
    load = {}
    for lesson in lessons:
        for key in ("teacher", "section"):
            name = (key, lesson[key])
            load[name] = load.get(name, 0) + 1
    for (kind, name), total in load.items():
        if total > week:
            raise ValueError(f"{kind.title()} {name} needs {total} classes but the week has {week} slots")
    if len(lessons) > week * len(rooms):
        raise ValueError("Not enough room space. Add rooms, days or time slots.")

    for _ in range(300):  # try again with a new random order if stuck
        order = sorted(lessons, key=lambda l: (-load[("teacher", l["teacher"])]
                                               - load[("section", l["section"])], random.random()))
        used, placed = set(), []
        for lesson in order:
            free = []
            for d in range(len(days)):
                for s in range(len(slots)):
                    room = next((r for r in rooms if ("room", r, d, s) not in used), None)
                    if (room and ("teacher", lesson["teacher"], d, s) not in used
                            and ("section", lesson["section"], d, s) not in used):
                        free.append((d, s, room))
            if not free:
                break

            def cost(option):  # spread a course and a section's classes across days
                today = [p for p in placed if p["day"] == option[0] and p["section"] == lesson["section"]]
                same = sum(p["course"] == lesson["course"] for p in today)
                return (same, len(today), option[1], random.random())

            d, s, room = min(free, key=cost)
            used |= {("teacher", lesson["teacher"], d, s), ("section", lesson["section"], d, s),
                     ("room", room, d, s)}
            placed.append({**lesson, "day": d, "slot": s, "room": room})
        if len(placed) == len(lessons):
            return {"days": days, "slots": slots, "lessons": placed}
    raise ValueError("No clash-free timetable found. Add rooms or time slots.")


class Handler(BaseHTTPRequestHandler):
    def send(self, content, kind="application/json", code=200):
        if not isinstance(content, str):
            content = json.dumps(content)
        body = content.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send(PAGE, "text/html")

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", 0))
            if self.headers.get("Content-Type") != "application/json" or not 0 < size <= 20000:
                raise ValueError("Invalid request or input too long")
            self.send(generate(json.loads(self.rfile.read(size))))
        except ValueError as e:
            self.send({"error": str(e)}, code=400)
        except (KeyError, TypeError, AttributeError):
            self.send({"error": "Please fill all fields correctly"}, code=400)


print("Open http://localhost:8000 in your browser (press Ctrl+C to stop)")
ThreadingHTTPServer(("localhost", 8000), Handler).serve_forever()