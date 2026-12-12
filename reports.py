from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet

def maintenance_pdf(frame):
    out=BytesIO()
    doc=SimpleDocTemplate(out,pagesize=A4,title="MechWorks Maintenance Report")
    styles=getSampleStyleSheet()
    story=[Paragraph("MechWorks — Maintenance Report",styles["Title"]),Spacer(1,12)]
    rows=[["ID","Equipment","Task","Due date","Status"]]
    for _,r in frame.iterrows():
        rows.append([str(r.get("id","")),str(r.get("equipment",""))[:35],str(r.get("task",""))[:55],
                     str(r.get("due_date","")),str(r.get("status",""))])
    table=Table(rows,repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#24364b")),
        ("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.4,colors.grey),
        ("FONTSIZE",(0,0),(-1,-1),8),("VALIGN",(0,0),(-1,-1),"TOP")]))
    story.append(table)
    doc.build(story)
    out.seek(0)
    return out
