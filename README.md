PiFrame

A lightweight, embeddable virtual file system (VFS) iFrame picker featuring a customizable Import button and a classic desktop-style file picker overlay.

Files

piframe.html — Self-contained customizable Import button and classic file picker overlay.

Quick Setup

Host piframe.html on your web server or static host (e.g., GitHub Pages).

Embed the button iFrame anywhere in your HTML:

<iframe
  id="piframe-btn"
  src="piframe-picker.html?mode=button&label=Import&style=blue&dir=/&filter=all"
  style="border:0;height:36px;width:120px;"
  scrolling="no">
</iframe>


Add the full-page overlay iFrame and postMessage bridge to your host page:

<div id="piframe-overlay" style="display:none;position:fixed;inset:0;z-index:2147483647;">
  <iframe id="piframe-frame" style="width:100%;height:100%;border:0;"></iframe>
</div>

<script>
  window.addEventListener('message', (event) => {
    const overlay = document.getElementById('piframe-overlay');
    const picker = document.getElementById('piframe-frame');
    if (!event.data || !event.data.type) return;

    if (event.data.type === 'VFS_OPEN_PICKER') {
      picker.src = 'piframe-picker.html?mode=picker&dir=' + encodeURIComponent(event.data.startDir || '/');
      overlay.style.display = 'block';
    } else if (event.data.type === 'VFS_PICKER_RESULT') {
      overlay.style.display = 'none';
      console.log('Selected file:', event.data.file);
    } else if (event.data.type === 'VFS_PICKER_CANCEL') {
      overlay.style.display = 'none';
    }
  });
</script>


Modifying the Virtual Filesystem

The virtual filesystem starts empty (/). Your website can create, update, or delete files and folders via window.VFS (writeFile, mkdir, delete, readFile) or postMessage (VFS_WRITE_FILE, VFS_CREATE_DIR, VFS_DELETE_NODE).
