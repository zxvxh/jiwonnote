from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape
from email.message import EmailMessage
from email.policy import SMTP
out=Path("qa/fixtures")
out.mkdir(exist_ok=True)
def office(path,entry,ns,rows,heading):
    p=lambda value: "<x:p><x:r><x:t>"+escape(value)+"</x:t></x:r></x:p>"
    table="<x:tbl>"+"".join("<x:tr>"+"".join("<x:tc>"+p(v)+"</x:tc>" for v in row)+"</x:tr>" for row in rows)+"</x:tbl>"
    xml='<?xml version="1.0" encoding="UTF-8"?><x:document xmlns:x="'+ns+'"><x:body>'+p(heading)+table+"</x:body></x:document>"
    with ZipFile(out/path,"w",ZIP_DEFLATED) as z:
        z.writestr(entry,xml)
        if path.endswith(".docx"):
            z.writestr("[Content_Types].xml",'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
            z.writestr("_rels/.rels",'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
office("engineering.docx","word/document.xml","http://schemas.openxmlformats.org/wordprocessingml/2006/main",[["지원 기업명","가상 모터기업","지원 직무","인버터 개발"],["공고명","2027년 동계 인턴 모집"],["성명","가상 이름"]],"입사지원서")
office("culture.hwpx","Contents/section0.xml","http://www.hancom.co.kr/hwpml/2011/paragraph",[["주최기관","가상 문화재단"],["대회명","청년 문화기획 공모전"],["지원 분야","문화기획"]],"참가신청서")
msg=EmailMessage(policy=SMTP);msg["From"]="test@example.invalid";msg["To"]="test@example.invalid";msg["Subject"]="가상 금융사 전형 안내";msg.set_content("기업명: 가상 금융사\n공고명: 재무 인턴\n1차 면접: 2027-01-15 14:00",charset="utf-8")
(out/"finance.eml").write_bytes(msg.as_bytes())
(out/"design.txt").write_bytes("지원 기업: 가상 디자인협회\n지원 직무: 시각디자인\n".encode("cp949"))
(out/"empty.docx").write_bytes(b"not a zip")
