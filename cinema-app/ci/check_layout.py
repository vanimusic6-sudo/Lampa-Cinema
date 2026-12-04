import sys, xml.etree.ElementTree as ET, re
path, expected, size = sys.argv[1:]
w,h = map(int,size.split('x'))
nodes = list(ET.parse(path).iter('node'))
matches = [n for n in nodes if expected in (n.get('text','')+' '+n.get('content-desc',''))]
if not matches:
    raise SystemExit('Expected element missing: '+expected)
for n in matches:
    bounds = re.findall(r'\d+',n.get('bounds',''))
    if len(bounds)==4:
        x1,y1,x2,y2 = map(int,bounds)
        if 0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h:
            print('Visible expected element:',expected,bounds)
            break
else:
    raise SystemExit('Expected element has no visible bounds: '+expected)
