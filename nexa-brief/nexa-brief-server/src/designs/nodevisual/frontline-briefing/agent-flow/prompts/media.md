Submit at least four distinct images. Each item needs an ID, a description of what it actually shows, a credit and a license. You can send up to twelve images and twelve clips per submission.

Use the ID prefix that matches the role of the item:
- `arc-` for a photograph or document. Send a direct HTTPS download.
- `bg-` for a full-frame background, such as clouds, concrete or a paper texture.
- `cut-` for a figure placed over a scene, such as a soldier, an aircraft, a vehicle or a portrait. Send a PNG or WebP with a transparent background; the server keeps the alpha channel.
- `vid-` for a moving clip. Send it in `clips` with a direct URL from Wikimedia Commons, the Internet Archive, Pexels or Pixabay. Use `start_seconds` and `end_seconds` to cut a window of up to 20 seconds from a long film. The server downloads each film once, removes black bars and prepares the clip for the player.

When the client can generate images, use them for reconstructions, backgrounds and cutouts that the archive cannot supply. Ask for a tightly dated reconstruction with plausible clothing, setting and material detail. For a cutout, ask for a single subject on a transparent background. Upload each file first: call the upload tool, `PUT` the file bytes to the returned URL, and submit the item with its `upload_id` and `generated: true`. Label every generated item as a reconstruction in its description and credit.

Prefer public-domain government films and photographs for historical footage, and record the exact source page in the credit. Wikimedia Commons limits downloads of original files: for a photograph, send the thumbnail URL at a standard width smaller than the original (1920, 1280 or 960 px, as returned by the Commons API with `iiurlwidth`). For a film, send the 480p or 720p transcode URL from `videoinfo` derivatives. Avoid graphic injury and bodies. Plan a strong final photograph or clip. Only use historical media with appropriate rights for the intended release.
