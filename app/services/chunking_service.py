import hashlib
import re

from app.services.parser_service import BlockType, ParsedBlock


def token_count(text: str) -> int:
    return len(re.findall(r"\w+", text))


def stable_chunk_id(document_id: str, text: str, chunk_index: int) -> str:
    normalized = re.sub(r"\s+", " ", text.strip().lower())
    digest = hashlib.sha256(f"{document_id}:{chunk_index}:{normalized}".encode("utf-8"))
    return digest.hexdigest()[:32]


def build_sections(blocks: list[ParsedBlock]) -> list[dict]:
    sections: list[dict] = []
    current = {"heading": "Document", "blocks": []}

    for block in blocks:
        if block.block_type == BlockType.TEXT and block.heading_level and block.heading_level > 0:
            if current["blocks"]:
                sections.append(current)
            current = {"heading": block.content, "blocks": []}
        else:
            current["blocks"].append(block)

    if current["blocks"]:
        sections.append(current)
    return sections


def block_text(block: ParsedBlock, asset_id: str | None = None) -> str:
    if block.block_type == BlockType.IMAGE:
        caption = block.caption or "Image extracted from the source document."
        marker = f"[asset:{asset_id}]" if asset_id else f"[image:{block.image_id}]"
        return f"{marker}\nImage caption: {caption}"
    if block.block_type == BlockType.TABLE:
        caption = f"Table caption: {block.caption}\n" if block.caption else ""
        return f"{caption}{block.content}"
    return block.content


def chunk_blocks(
    document_id: str,
    document_name: str,
    sections: list[dict],
    max_tokens: int = 450,
) -> list[dict]:
    chunks: list[dict] = []

    for section in sections:
        heading = section["heading"]
        current_parts = [f"[Heading: {heading}]"]
        current_assets: list[dict] = []

        for block in section["blocks"]:
            asset_id = block.metadata.get("asset_id") if block.metadata else None
            text = block_text(block, asset_id=asset_id)
            projected = "\n\n".join([*current_parts, text])
            if token_count(projected) > max_tokens and len(current_parts) > 1:
                chunk_index = len(chunks)
                chunk_text = "\n\n".join(current_parts)
                chunks.append(
                    {
                        "document_id": document_id,
                        "document_name": document_name,
                        "chunk_id": stable_chunk_id(document_id, chunk_text, chunk_index),
                        "chunk_index": chunk_index,
                        "text": chunk_text,
                        "section_path": [heading],
                        "token_count": token_count(chunk_text),
                        "assets": current_assets,
                    }
                )
                current_parts = [f"[Heading: {heading}]", text]
                current_assets = []
            else:
                current_parts.append(text)

            if block.block_type == BlockType.IMAGE:
                current_assets.append(
                    {
                        "asset_id": asset_id,
                        "source_image_id": block.image_id,
                        "caption": block.caption,
                        "block_index": block.elem_index,
                        "type": "image",
                    }
                )

        if len(current_parts) > 1:
            chunk_index = len(chunks)
            chunk_text = "\n\n".join(current_parts)
            chunks.append(
                {
                    "document_id": document_id,
                    "document_name": document_name,
                    "chunk_id": stable_chunk_id(document_id, chunk_text, chunk_index),
                    "chunk_index": chunk_index,
                    "text": chunk_text,
                    "section_path": [heading],
                    "token_count": token_count(chunk_text),
                    "assets": current_assets,
                }
            )
    return chunks
