"""Render the one-page 2025 review from the SQL results. Requires ReportLab."""
from pathlib import Path
import csv
import sqlite3

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'outputs'
font_dir = ROOT / 'docs' / 'fonts'
for face, file in [('Lato', 'Lato_400Regular.ttf'), ('Bold', 'Lato_700Bold.ttf')]:
    pdfmetrics.registerFont(TTFont(face, str(font_dir / file)))
with sqlite3.connect((OUT / 'upi.sqlite').as_uri() + '?mode=ro', uri=True) as db:
    db.row_factory = sqlite3.Row
    top = db.execute('SELECT * FROM leaderboard ORDER BY impact_rank LIMIT 3').fetchall()
    annual = db.execute("SELECT * FROM sensitivity WHERE scope='All observations'").fetchone()
    months = db.execute("SELECT * FROM monthly ORDER BY period").fetchall()
    bridge = db.execute("SELECT * FROM bridge WHERE period='2025-08-01'").fetchone()
    boi = db.execute("SELECT technical_rate FROM observations WHERE member='Bank of India' "
                     "AND period BETWEEN '2025-07-01' AND '2025-09-01' ORDER BY period").fetchall()
with (ROOT/'data'/'sources.csv').open(encoding='utf-8') as stream:
    archive = next(csv.DictReader(stream))['archive_url'].rsplit('/',1)[0]
    archive = archive.replace('raw.githubusercontent.com','github.com').replace('upi-pulse/','upi-pulse/tree/')
W, H = A4
L, R = 38, W-38
ink, teal, blue = '#11333D', '#006F66', '#5B7D90'
grey, rule, pale, orange = '#49626B', '#D4E0DE', '#E8F4F1', '#B14515'
white = '#FFFFFF'
c = Canvas(str(OUT / 'UPI-Brief.pdf'), pagesize=A4, invariant=1)
c.setTitle('UPI Lens | Payment reliability in India, 2025')
c.setAuthor('Shwetansh Kumar')


def label(x,y,t,size=10,face='Lato',colour=ink,align='left',limit=None):
    width = pdfmetrics.stringWidth(t,face,size)
    if limit and width > limit:
        raise ValueError(f"{width:.0f} points exceed {limit} in {t}")
    c.setFont(face,size)
    c.setFillColor(HexColor(colour))
    fn={'left': c.drawString, 'right': c.drawRightString, 'mid': c.drawCentredString}[align]
    fn(x,H-y,t)


def box(x,y,w,h,colour,r=0):
    c.setFillColor(HexColor(colour))
    c.roundRect(x,H-y-h,w,h,r,stroke=0,fill=1)


def line(x1,y1,x2,y2,colour=rule,width=.6):
    c.setStrokeColor(HexColor(colour))
    c.setLineWidth(width)
    c.line(x1,H-y1,x2,H-y2)


def link(x,y,t,url):
    label(x,y,t,8.7,'Bold',teal)
    end = x + pdfmetrics.stringWidth(t, 'Bold', 8.7)
    line(x,y+1.5,end,y+1.5,teal,.45)
    c.linkURL(url,(x,H-y-3,end,H-y+9),relative=0,thickness=0)


box(L,28,20,20,teal,4)
for dx, height in [(4,7),(9,12),(14,5)]:
    box(L+dx,44-height,2.6,height,white)
label(66,42,'UPI LENS     /     INDIA',9,'Bold',teal)
label(R,42,'Shwetansh Kumar     /     January–December 2025',9.4,'Bold',grey,'right')
line(L,59,R,59)
label(L,96,'UPI payment reliability',32,'Bold')
label(L,124,f"Three banks handled {annual['top3_volume_share']:.1%} of attempts in the sample and accounted for",
      14.3,limit=520)
label(L,144,f"{annual['top3_technical_share']:.1%} of estimated technical declines.",14.3,'Bold',teal)
box(L,163,R-L,65,ink,7)
stats = [('Payment attempts',f"{annual['volume_m']/1000:.2f}B"),
         ('Estimated technical declines',f"{annual['technical_m']:.2f}M"),
         ('Technical decline rate',f"{annual['technical_rate']:.3%}")]
for i,(name,value) in enumerate(stats):
    x=[L+16,215,415][i]
    if i: line(x-17,176,x-17,215,'#44626B')
    label(x,184,name,9.4,'Bold','#C6DEDC')
    label(x,211,value,21,'Bold',white)
label(L,260,'Which members warrant a closer look?',16.2,'Bold')
label(L,278,'Bars run from 0% to 40% and show each bank’s share of the sample’s attempts or technical declines.',10,colour=grey)
for x,t in [(L,'Sending bank'),(204,'Attempt share'),(344,'Decline share'),(R,'Est. declines')]:
    label(x,302,t,9.6,'Bold',grey,'right' if x==R else 'left')
line(L,310,R,310)
for i,row in enumerate(top):
    y=329+i*27
    label(L,y,row['member'].replace(' Limited',''),10.7,'Bold',limit=160)
    for x,col,color in [(204,'volume_share',blue),(344,'technical_share',teal)]:
        box(x,y-7,74,7,'#E3EBEB',2)
        box(x,y-7,74*row[col]/.40,7,color,1)
        label(x+112,y,f"{row[col]:.1%}",10.3,'Bold',color,'right')
    label(R,y,f"{row['technical_m']:.1f}M",10.8,'Bold',ink,'right')
    line(L,y+9,R,y+9)
label(L,411,"State Bank of India had the most technical declines. Bank of India had the highest rate of the three",
      10.4,limit=520)
label(L,425,f"at {top[1]['technical_rate']:.2%}, compared with {top[0]['technical_rate']:.2%} for State Bank of India.",10.4)
label(L,460,'What changed in August?',16.2,'Bold')
label(L,479,'Monthly technical decline rate',10,'Bold',grey)
X=lambda i: 72+i*22.25
Y=lambda v: 602-v*100/.60*103
for tick in [0,.002,.004,.006]:
    y=Y(tick)
    line(66,y,324,y)
    label(59,y+3,f'{tick:.1%}',8.5,'Lato',grey,'right')
labels="Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
rates=[r['technical_rate'] for r in months]
for i,v in enumerate(rates):
    if i: line(X(i-1),Y(rates[i-1]),X(i),Y(v),teal,1.85)
for i,v in enumerate(rates):
    c.setFillColor(HexColor(orange if i==7 else teal))
    c.circle(X(i),H-Y(v),3.4 if i in (4,7) else 2.1,fill=1,stroke=0)
    label(X(i),615,labels[i],8.2,'Lato',grey,'mid')
    if i in (4,7):
        label(X(i),Y(v)+(15 if i==4 else -9),f'{v:.3%}',9.2,'Bold',orange if i==7 else teal,'mid')
line(341,477,341,617)
label(358,479,'July to August',10,'Bold',grey)
label(358,507,f"+{bridge['change_m']:.2f}M",21,'Bold',orange)
label(358,522,'additional technical declines, estimated',9.5,'Lato',grey,limit=201)
for idx,(t,key) in enumerate([('Changes in rates','rate_effect_m'),('Changes in volume','volume_effect_m'),
                              ('Entries and exits','membership_effect_m')]):
    y=547+23*idx
    label(358,y,t,10.2)
    label(R,y,f"{bridge[key]:+.2f}M".replace('-','−'),10.2,'Bold',ink,'right')
    line(358,y+6,R,y+6)
label(L,641,f"Bank of India’s rate rose from {boi[0][0]:.2%} in July to {boi[1][0]:.2%} in August, then fell to {boi[2][0]:.2%} in September.",
      10.5,limit=520)
box(L,661,R-L,73,pale,7)
label(L+15,682,'Recommended investigation',11.5,'Bold',teal)
label(L+15,702,'Check State Bank of India’s high-volume periods and Bank of India’s August spike against daily',
      10.5,limit=490)
label(L+15,717,'response codes and retry logs. Monthly totals alone cannot identify the cause of a decline.',10.5,limit=490)
line(L,751,R,751)
label(L,768,'Scope and calculation',9.1,'Bold',ink)
label(L,782,'NPCI’s monthly top 50 sending members yielded 600 records across 58 distinct member labels. Each estimate multiplies',
      8.8,colour=grey,limit=520)
label(L,795,'reported attempts by a rounded rate. Repeat attempts may appear. B means billion and M means million.',8.8,colour=grey,limit=520)
link(L,814,'NPCI UPI Ecosystem Statistics','https://www.npci.org.in/product/ecosystem-statistics/upi')
link(186,814,'Archived monthly responses',archive)
label(R,814,'01 / 01',8.7,'Bold',grey,'right')
c.showPage()
c.save()
