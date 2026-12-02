import sys,unittest,tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import generate as g
class Tests(unittest.TestCase):
 def test_article(self):
  a=g.article(b'<html><head><meta property="og:type" content="article"><meta property="og:title" content="Noticia &amp; prueba"><meta property="og:image" content="/a.jpg"><meta property="article:published_time" content="2026-12-02T12:00:00-03:00"></head></html>','https://example.com/n')
  self.assertEqual(a['title'],'Noticia & prueba');self.assertEqual(a['image'],'https://example.com/a.jpg');self.assertEqual(a['published'],'2026-12-02T15:00:00+00:00')
 def test_reject_home(self):self.assertIsNone(g.article(b'<h1>Inicio</h1>','https://example.com/'))
 def test_xml(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'test.xml';g.write_feed(p,'Prueba','https://example.com/',[{'title':'A & B','link':'https://example.com/n','description':'Texto','source':'Prueba','discovered':'2026-12-02T12:00:00+00:00','image':'https://example.com/a.jpg'}]);r=ET.parse(p);self.assertEqual(r.findtext('./channel/item/title'),'A & B');self.assertEqual(r.findtext('./channel/item/article_image'),'https://example.com/a.jpg')
if __name__=='__main__':unittest.main()
