# PiFrame

A lightweight, embeddable virtual file system (VFS) iFrame picker featuring a customizable **Import** button and a classic desktop-style file picker overlay.

## Files

* `piframe-picker.html` — Self-contained customizable Import button and classic file picker overlay.
* `server.py` — Zero-dependency Python 3 server for hosting PiFrame and real files on a Raspberry Pi.

## Quick Setup

1. Host `piframe-picker.html` on your web server or static host (e.g., GitHub Pages).

2. Embed the button iFrame anywhere in your HTML:

```
<iframe
  id="piframe-btn"
  src="piframe-picker.html?mode=button&label=Import&style=blue&dir=/&filter=all"
  style="border:0;height:36px;width:120px;"
  scrolling="no">
</iframe>

```

3. Add the full-page overlay iFrame and `postMessage` bridge to your host page:

```
<div id="piframe-overlay" style="display:none;position:fixed;inset:0;z-index:2147483647;">
  <iframe id="piframe-frame" style="width:100%;height:100%;border:0;"></iframe>
</div>

<script>
  window.addEventListener('message', (event) => {
    const overlay = document.getElementById('piframe-overlay');
    const picker = document.getElementById('piframe-frame');
    if (!event.data || !event.data.type) return;

    if (event.data.type === 'VFS_OPEN_PICKER') {
      const apiParam = event.data.api ? '&api=' + encodeURIComponent(event.data.api) : '';
      picker.src = 'piframe-picker.html?mode=picker&dir=' + encodeURIComponent(event.data.startDir || '/') + apiParam;
      overlay.style.display = 'block';
    } else if (event.data.type === 'VFS_PICKER_RESULT') {
      overlay.style.display = 'none';
      console.log('Selected file:', event.data.file);
    } else if (event.data.type === 'VFS_PICKER_CANCEL') {
      overlay.style.display = 'none';
    }
  });
</script>

```

## Modifying the Virtual Filesystem

The virtual filesystem starts empty (`/`). Your website can create, update, or delete files and folders via `window.VFS` (`writeFile`, `mkdir`, `delete`, `readFile`) or `postMessage` (`VFS_WRITE_FILE`, `VFS_CREATE_DIR`, `VFS_DELETE_NODE`).

## Hosting on a Raspberry Pi

Run the included zero-dependency Python 3 server on your Raspberry Pi to serve a real local directory over HTTP:

```bash
python3 server.py --root ./vfs-files --port 8080
```

Then point your button and picker iFrames to the Raspberry Pi using `?api=auto` (when hosted on the Pi) or `?api=http://raspberrypi.local:8080` (when embedded on another site):

```html
<iframe
  id="piframe-btn"
  src="http://raspberrypi.local:8080/piframe-picker.html?mode=button&label=Import&api=http://raspberrypi.local:8080"
  style="border:0;height:36px;width:120px;"
  scrolling="no">
</iframe>
```

### Raspberry Pi REST Endpoints

* `GET /api/vfs/list?dir=/` — List files and folders inside `--root`
* `GET /api/vfs/read?path=/file.txt` — Read file contents (UTF-8 or base64)
* `POST /api/vfs/write` — Write a file (`{"path": "/file.txt", "content": "..."}`)
* `POST /api/vfs/mkdir` — Create a directory (`{"path": "/folder"}`)
* `POST /api/vfs/delete` — Delete a file or folder (`{"path": "/file.txt"}`)

## Triggering the Picker Directly (Without the Button iFrame)

You can also trigger the file picker directly from your own button or JavaScript:

* **From your host page overlay:** Post `VFS_OPEN_PICKER` directly to `window` (or open `?mode=picker` in the overlay iFrame):

```js
window.postMessage({ type: 'VFS_OPEN_PICKER', startDir: '/', filterKey: 'all' }, '*');
```

* **Directly via `PiFrame.open()`:** If `piframe-picker.html` is loaded in the same origin or directly, call `window.PiFrame.open()` (returns a Promise resolving to the selected file or `null`):

```js
const file = await window.PiFrame.open({ dir: '/', filter: 'all', api: 'auto' });
```

## Customizing "Files of type"

You can customize the **Files of type** dropdown via URL parameters or JavaScript:

* **URL `?accept=`** (shorthand for extensions):
  `piframe-picker.html?accept=.png,.jpg,.t5pkg`
* **URL `?types=`** (`Label|ext1,ext2;Label2|ext3`):
  `piframe-picker.html?types=Images%20(*.png,*.jpg)|.png,.jpg;All%20Files%20(*.*)|*`
* **JavaScript / `postMessage`:**

```js
PiFrame.open({
  dir: '/',
  types: [
    { label: 'Python Scripts (*.py)', exts: ['.py'] },
    { label: 'All Files (*.*)', exts: ['*'] }
  ]
});
```
