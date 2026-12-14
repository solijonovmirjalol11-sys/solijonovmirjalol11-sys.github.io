"""EduPage jadvalini yuklab, jadval.json fayliga saqlaydi."""
import datetime, json, urllib.request

BASE = "https://time.edupage.org/timetable/server/"


def call(path, args):
    body = json.dumps({"__args": args, "__gsh": "00000000"}).encode()
    req = urllib.request.Request(BASE + path, body, {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://time.edupage.org/timetable/",
    })
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if "r" not in data:
        raise SystemExit(f"Kutilmagan javob: {str(data)[:300]}")
    return data["r"]


def convert(tables):
    t = {x["id"]: x.get("data_rows", []) for x in tables}
    by = lambda name: {row["id"]: row for row in t.get(name, [])}
    subjects, teachers, rooms = by("subjects"), by("teachers"), by("classrooms")
    groups, lessons, weeks = by("groups"), by("lessons"), t.get("weeks", [])
    periods = {str(p.get("period", p["id"])): p for p in t.get("periods", [])}
    names = lambda table, ids: ", ".join(
        table[i].get("name") or table[i].get("short", "") for i in ids if i in table)

    result = {c["id"]: {"name": c.get("name") or c.get("short"), "lessons": []}
              for c in t.get("classes", [])}
    for card in t.get("cards", []):
        lesson = lessons.get(card.get("lessonid"))
        if not lesson or not card.get("period") or not card.get("days"):
            continue  # jadvalga qo'yilmagan dars
        week = ""
        mask = card.get("weeks", "")
        if "0" in mask and "1" in mask:
            week = ", ".join(w.get("name", "") for w, bit in zip(weeks, mask) if bit == "1")
        first = int(card["period"])
        length = int(lesson.get("durationperiods") or 1)
        start = periods.get(str(first), {})
        end = periods.get(str(first + length - 1), start)
        for day, bit in enumerate(card["days"]):
            if bit != "1":
                continue
            for class_id in lesson.get("classids", []):
                if class_id not in result:
                    continue
                group = [groups[g]["name"] for g in lesson.get("groupids", [])
                         if g in groups and not groups[g].get("entireclass")
                         and groups[g].get("classid") == class_id]
                result[class_id]["lessons"].append({
                    "day": day,
                    "period": first,
                    "start": start.get("starttime", ""),
                    "end": end.get("endtime", ""),
                    "subject": names(subjects, [lesson.get("subjectid")]),
                    "teacher": names(teachers, lesson.get("teacherids", [])),
                    "room": names(rooms, card.get("classroomids", [])),
                    "group": ", ".join(group),
                    "week": week,
                })
    for c in result.values():
        c["lessons"].sort(key=lambda x: (x["day"], x["period"], x["group"]))
    return sorted(result.values(), key=lambda c: c["name"])


def main():
    today = datetime.date.today()
    year = today.year if today.month >= 8 else today.year - 1  # o'quv yili
    viewer = call("ttviewer.js?__func=getTTViewerData", [None, year])
    num = viewer["regular"]["default_num"]
    data = call("regulartt.js?__func=regularttGetData", [None, str(num)])
    classes = convert(data["dbiAccessorRes"]["tables"])
    if not any(c["lessons"] for c in classes):
        raise SystemExit("Darslar topilmadi, eski fayl saqlab qolindi.")
    with open("jadval.json", "w", encoding="utf-8") as f:
        json.dump({"updated": today.isoformat(), "classes": classes}, f, ensure_ascii=False)
    print(f"{len(classes)} ta guruh saqlandi")


if __name__ == "__main__":
    main()
