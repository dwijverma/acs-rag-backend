from dataclasses import dataclass, field
from enum import Enum
from io import BytesIO
from pathlib import Path
import base64
import zipfile
import xml.etree.ElementTree as ET

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader


class BlockType(str, Enum):
    TEXT = "text"
    TABLE = "table"
    IMAGE = "image"


@dataclass
class ParsedBlock:
    block_type: BlockType
    content: str
    elem_index: int
    page_index: int = 0
    heading_level: int | None = None
    parent_id: int | None = None
    caption: str | None = None
    image_id: str | None = None
    image_format: str | None = None
    image_base64: str | None = None
    mime_type: str | None = None
    metadata: dict = field(default_factory=dict)


def _paragraph_text(para: Paragraph) -> str:
    return para.text.strip()


def _heading_level(para: Paragraph) -> int:
    style_name = (para.style.name if para.style else "").lower()
    if style_name.startswith("heading"):
        suffix = "".join(ch for ch in style_name if ch.isdigit())
        return int(suffix or 1)

    sizes = [run.font.size.pt for run in para.runs if run.font.size]
    if not sizes:
        return 0
    avg = sum(sizes) / len(sizes)
    if avg > 14:
        return 1
    if 12 <= avg <= 14:
        return 2
    return 0


def _table_to_markdown(table: Table) -> str:
    rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    normalized = [row + [""] * (width - len(row)) for row in rows]
    header = normalized[0]
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * width) + " |",
    ]
    for row in normalized[1:]:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def _image_map(file_stream: BytesIO) -> dict[str, tuple[bytes, str, str]]:
    file_stream.seek(0)
    mapping: dict[str, tuple[bytes, str, str]] = {}
    with zipfile.ZipFile(file_stream) as doc_zip:
        rels_xml = doc_zip.read("word/_rels/document.xml.rels")
        rel_tree = ET.fromstring(rels_xml)
        for rel in rel_tree:
            rel_type = rel.get("Type", "")
            rel_target = rel.get("Target", "")
            rel_id = rel.get("Id", "")
            if "image" not in rel_type.lower() or not rel_id:
                continue
            image_path = "word/" + rel_target
            image_bytes = doc_zip.read(image_path)
            extension = Path(rel_target).suffix.lstrip(".").lower() or "png"
            mime_type = f"image/{'jpeg' if extension in {'jpg', 'jpeg'} else extension}"
            mapping[rel_id] = (image_bytes, extension, mime_type)
    return mapping


def _images_from_para(
    para: Paragraph,
    elem_index: int,
    parent_id: int | None,
    images: dict[str, tuple[bytes, str, str]],
) -> list[ParsedBlock]:
    blocks = []
    for run in para.runs:
        for elem in run._r.iter():
            if elem.tag.split("}")[-1] != "blip":
                continue
            rel_id = elem.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
            )
            if not rel_id or rel_id not in images:
                continue
            image_bytes, image_ext, mime_type = images[rel_id]
            blocks.append(
                ParsedBlock(
                    block_type=BlockType.IMAGE,
                    content=f"[Image: {rel_id}]",
                    elem_index=elem_index,
                    parent_id=parent_id,
                    image_id=rel_id,
                    image_format=image_ext,
                    mime_type=mime_type,
                    image_base64=base64.b64encode(image_bytes).decode("utf-8"),
                    metadata={"size_bytes": len(image_bytes)},
                )
            )
    return blocks


async def parse_document(filename: str, content: bytes) -> list[ParsedBlock]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".docx":
        return _parse_docx(content)
    if suffix == ".pdf":
        return _parse_pdf(content)
    raise ValueError(f"Unsupported file type: {suffix}")


def _parse_docx(content: bytes) -> list[ParsedBlock]:
    file_stream = BytesIO(content)
    document = Document(file_stream)
    images = _image_map(file_stream)
    parent_chain: list[tuple[int, int]] = []
    blocks: list[ParsedBlock] = []

    for index, child in enumerate(document.element.body):
        tag = child.tag.split("}")[-1]
        if tag == "p":
            para = Paragraph(child, document)
            text = _paragraph_text(para)
            level = _heading_level(para)
            parent_id = parent_chain[-1][1] if parent_chain else None

            if level > 0:
                while parent_chain and parent_chain[-1][0] >= level:
                    parent_chain.pop()
                parent_id = parent_chain[-1][1] if parent_chain else None
                parent_chain.append((level, index))

            if text:
                blocks.append(
                    ParsedBlock(
                        block_type=BlockType.TEXT,
                        content=text,
                        elem_index=index,
                        heading_level=level,
                        parent_id=parent_id,
                    )
                )
            blocks.extend(_images_from_para(para, index, parent_id, images))

        elif tag == "tbl":
            table = Table(child, document)
            parent_id = parent_chain[-1][1] if parent_chain else None
            blocks.append(
                ParsedBlock(
                    block_type=BlockType.TABLE,
                    content=_table_to_markdown(table),
                    elem_index=index,
                    parent_id=parent_id,
                )
            )
    return blocks


def _parse_pdf(content: bytes) -> list[ParsedBlock]:
    reader = PdfReader(BytesIO(content))
    blocks: list[ParsedBlock] = []
    for page_index, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if text:
            blocks.append(
                ParsedBlock(
                    block_type=BlockType.TEXT,
                    content=text,
                    elem_index=page_index,
                    page_index=page_index,
                    heading_level=1 if page_index == 0 else 0,
                )
            )
    return blocks
