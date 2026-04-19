# Django Host Bridge

`BhaashikMorphologician` can be mounted into `DjangoCoreExtensibleProject` as a
plugin app so web-hosted morphology surfaces go through the shared Django host
instead of each project growing a separate host stack.

Current plugin app:

- app: `bhaashik.morph.django_bridge`
- urls: `bhaashik.morph.django_bridge.urls`
- recommended mount prefix: `tools/morph`

Example host wiring:

```bash
export DCE_PLUGIN_APPS="bhaashik.morph.django_bridge"
export DCE_PLUGIN_URLS="tools/morph=bhaashik.morph.django_bridge.urls"
export PYTHONPATH="../BhaashikMorphologician/src${PYTHONPATH:+:$PYTHONPATH}"
python manage.py runserver
```

This bridge exposes:

- an HTML dashboard at `/tools/morph/`
- JSON overview at `/tools/morph/overview.json`
- runtime preview data at `/tools/morph/runtime-preview/`
- verified Hindi tagset preview data at `/tools/morph/hindi-tagset/`

Desktop wrapping remains a `BhaashikPyClient` responsibility.

