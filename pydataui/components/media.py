from __future__ import annotations
import base64
import io
from typing import Any, List, Optional
from .base import Component
from ..utils import escape_html

def _normalize_media_src(src: Any, default_mime: str = "image/png") -> str:
    if isinstance(src, bytes):
        b64 = base64.b64encode(src).decode("utf-8")
        return f"data:{default_mime};base64,{b64}"
    if hasattr(src, "read") and callable(src.read):
        b = src.read()
        b64 = base64.b64encode(b).decode("utf-8")
        return f"data:{default_mime};base64,{b64}"
    if hasattr(src, "save") and callable(src.save):
        buf = io.BytesIO()
        src.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{b64}"
    return str(src)

class Image(Component):
    tag = 'img'
    def __init__(
        self,
        src='',
        alt='',
        caption=None,
        width=None,
        height=None,
        fit='cover',
        rounded=False,
        fallback=None,
        lazy=True,
        priority=False,
        optimize=False,
        quality=80,
        sizes=None,
        srcset_widths=None,
        placeholder=None,
        blur_data_url=None,
        **props,
    ):
        super().__init__(**props)
        self.raw_src = src
        self.caption = caption
        self.priority = bool(priority)
        self.optimize = bool(optimize)
        self.quality = max(10, min(95, int(quality)))
        self.sizes_attr = sizes
        self.srcset_widths = list(srcset_widths) if srcset_widths else None
        self.placeholder = placeholder
        self.blur_data_url = blur_data_url
        if self.placeholder == "blur":
            default_blur = (
                "data:image/svg+xml;base64,"
                "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI4IiBoZWlnaHQ9IjUiPjxyZWN0IHdpZHRoPSI4IiBoZWlnaHQ9IjUiIGZpbGw9IiMxZTI5M2IiLz48L3N2Zz4="
            )
            bg_uri = self.blur_data_url or default_blur
            existing_style = self.style if isinstance(self.style, str) else ""
            blur_css = (
                f"background-image: url('{bg_uri}'); background-size: cover; "
                f"filter: blur(12px); transition: filter 250ms ease-out;"
            )
            self.style = f"{existing_style}; {blur_css}".strip("; ") if existing_style else blur_css
            self.props.setdefault("onload", "this.style.filter='none';this.style.backgroundImage='none';")
        normalized_src = _normalize_media_src(src, "image/png")
        self._opt_local_src: Optional[str] = None
        is_local_img = (
            isinstance(src, str)
            and normalized_src.startswith('/')
            and not normalized_src.startswith('//')
            and not normalized_src.lower().endswith('.svg')
        )
        is_allowed_remote = False
        if self.optimize and not is_local_img and isinstance(src, str) and normalized_src.startswith(('https://', 'http://')):
            try:
                from fnmatch import fnmatch
                from urllib.parse import urlsplit
                from ..app import App
                act_app = App.get_active_app()
                patterns = getattr(getattr(act_app, 'config', None), 'image_remote_patterns', None) or ()
                host = (urlsplit(normalized_src).hostname or '').lower()
                if host and any(fnmatch(host, str(pat).lower()) for pat in patterns):
                    is_allowed_remote = True
            except Exception:
                is_allowed_remote = False
        if self.optimize and (is_local_img or is_allowed_remote):
            from urllib.parse import quote
            self._opt_local_src = normalized_src
            w_param = f"&w={int(width)}" if isinstance(width, int) and width > 0 else ""
            normalized_src = f"/_pdu/image?src={quote(normalized_src, safe='/')}{w_param}&q={self.quality}"
        self.props['src'] = normalized_src
        self.props['alt'] = alt or (caption or '')
        self.props.setdefault('decoding', 'async')
        if self.priority:
            self.props['loading'] = 'eager'
            self.props['fetchpriority'] = 'high'
        elif lazy:
            self.props.setdefault('loading', 'lazy')
        if isinstance(width, int) and width > 0:
            self.props.setdefault('width', str(width))
        if isinstance(height, int) and height > 0:
            self.props.setdefault('height', str(height))
        self.width = width
        self.height = height
        self.fit = fit
        self.rounded = rounded
        self.fallback = fallback
        
    def _get_classes(self) -> List[str]:
        classes = super()._get_classes() + ['pdu-image', 'max-w-full']
        if self.rounded: classes.append('pdu-image-rounded rounded-xl')
        classes.append(f'pdu-object-{self.fit}')
        return classes
        
    def _get_style_string(self) -> str:
        s = super()._get_style_string()
        if self.width:
            w_val = f"{self.width}px" if isinstance(self.width, (int, float)) else str(self.width)
            s += f" width: {w_val};"
        if self.height:
            h_val = f"{self.height}px" if isinstance(self.height, (int, float)) else str(self.height)
            s += f" height: {h_val};"
        return s.strip()

    def render(self, state_snapshot: dict) -> str:
        if self.optimize and self._opt_local_src:
            from urllib.parse import quote
            from ..state import _current_root_path
            prefix = _current_root_path.get().rstrip('/')
            if isinstance(self.props.get('src'), str) and self.props['src'].startswith('/_pdu/image') and prefix and not self.props['src'].startswith(prefix + '/'):
                self.props['src'] = prefix + self.props['src']
            if 'srcset' not in self.props:
                if self.srcset_widths:
                    widths = self.srcset_widths
                elif isinstance(self.width, int) and self.width > 0:
                    widths = sorted({self.width, min(self.width * 2, 1920)})
                else:
                    widths = [320, 640, 1024]
                q_src = quote(self._opt_local_src, safe='/')
                self.props['srcset'] = ", ".join(
                    f"{prefix}/_pdu/image?src={q_src}&w={int(bw)}&q={self.quality} {int(bw)}w"
                    for bw in widths
                )
                self.props.setdefault('sizes', self.sizes_attr or "(max-width: 768px) 100vw, 50vw")
        if self.priority:
            try:
                from ..state import _priority_image_preloads
                bucket = _priority_image_preloads.get()
                src_val = self.props.get('src')
                if bucket is not None and isinstance(src_val, str) and src_val and not src_val.startswith('data:'):
                    bucket.append({
                        'href': src_val,
                        'srcset': self.props.get('srcset'),
                        'sizes': self.props.get('sizes'),
                    })
            except Exception:
                pass
        attrs = self._build_attrs(state_snapshot)
        img_html = f"<{self.tag} {attrs}/>"
        if self.caption:
            return f"<figure class='pdu-media-figure inline-block my-2'>{img_html}<figcaption class='text-xs text-muted-foreground mt-1.5 text-center font-medium'>{escape_html(self.caption)}</figcaption></figure>"
        return img_html

class Video(Component):
    tag = 'video'
    def __init__(self, src='', poster=None, caption=None, controls=True, autoplay=False, muted=False, loop=False, width=None, height=None, aspect=None, fit=None, **props):
        super().__init__(**props)
        self.caption = caption
        self.props['src'] = _normalize_media_src(src, "video/mp4")
        if poster: self.props['poster'] = poster
        if controls: self.props['controls'] = 'controls'
        if autoplay: self.props['autoplay'] = 'autoplay'
        if muted: self.props['muted'] = 'muted'
        if loop: self.props['loop'] = 'loop'
        self.width = width
        self.height = height
        self.aspect = aspect
        self.fit = fit
        
    def _get_classes(self) -> List[str]:
        return super()._get_classes() + ['pdu-video', 'max-w-full', 'rounded-xl']
        
    def _get_style_string(self) -> str:
        s = super()._get_style_string()
        if self.width:
            w_val = f"{self.width}px" if isinstance(self.width, (int, float)) else str(self.width)
            s += f" width: {w_val};"
        if self.height:
            h_val = f"{self.height}px" if isinstance(self.height, (int, float)) else str(self.height)
            s += f" height: {h_val};"
        if self.aspect:
            s += f" aspect-ratio: {self.aspect};"
        if self.fit:
            s += f" object-fit: {self.fit};"
        return s.strip()
        
    def render(self, state_snapshot: dict) -> str:
        attrs = self._build_attrs(state_snapshot)
        vid_html = f"<{self.tag} {attrs}></{self.tag}>"
        if self.caption:
            return f"<figure class='pdu-media-figure inline-block my-2'>{vid_html}<figcaption class='text-xs text-muted-foreground mt-1.5 text-center font-medium'>{escape_html(self.caption)}</figcaption></figure>"
        return vid_html

class Audio(Component):
    tag = 'audio'
    def __init__(self, src='', caption=None, controls=True, autoplay=False, muted=False, loop=False, **props):
        super().__init__(**props)
        self.caption = caption
        self.props['src'] = _normalize_media_src(src, "audio/mp3")
        if controls: self.props['controls'] = 'controls'
        if autoplay: self.props['autoplay'] = 'autoplay'
        if muted: self.props['muted'] = 'muted'
        if loop: self.props['loop'] = 'loop'
        
    def _get_classes(self) -> List[str]:
        return super()._get_classes() + ['pdu-audio', 'w-full', 'my-2']
        
    def render(self, state_snapshot: dict) -> str:
        attrs = self._build_attrs(state_snapshot)
        aud_html = f"<{self.tag} {attrs}></{self.tag}>"
        if self.caption:
            return f"<figure class='pdu-media-figure block my-2'>{aud_html}<figcaption class='text-xs text-muted-foreground mt-1 text-center font-medium'>{escape_html(self.caption)}</figcaption></figure>"
        return aud_html

class Icon(Component):
    tag = 'span'
    def __init__(self, name='', size='md', color=None, **props):
        super().__init__(**props)
        self.name = name
        self.size = size
        self.color = color
        
    def _get_classes(self) -> List[str]:
        classes = super()._get_classes() + ['pdu-icon', f'pdu-icon-{self.size}']
        if self.color: classes.append(f'pdu-text-{self.color}')
        return classes
        
    def render(self, state_snapshot: dict) -> str:
        attrs = self._build_attrs(state_snapshot)
        name = escape_html(str(self._resolve_value(self.name, state_snapshot)))
        return f"<{self.tag} {attrs}>{name}</{self.tag}>"
