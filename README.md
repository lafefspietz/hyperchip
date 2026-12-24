# [hyperchip](https://github.com/lafefspietz/hyperchip)

[Microchips](https://en.wikipedia.org/wiki/Integrated_circuit) as [hypertext](https://en.wikipedia.org/wiki/Hypertext) using [qrcodes](https://en.wikipedia.org/wiki/QR_code) of a [zenodo](https://en.wikipedia.org/wiki/Zenodo) [doi](https://en.wikipedia.org/wiki/Digital_object_identifier) which points back to this repository. A collection of [free software](https://en.wikipedia.org/wiki/Free_and_open-source_software) creates [gds files](https://en.wikipedia.org/wiki/GDSII) which can be used in the design of microchips.

This repository represents a system of files designed to be replicated freely, to link any given microfabricated device with a permanent global DOI the metadata of which points to the live data on the project, including live physical instances of a design or technology.

## [https://doi.org/10.5281/zenodo.25580876](https://doi.org/10.5281/zenodo.25580876)

![hyperchip.svg](hyperchip.svg)

![hyperchip.png](hyperchip.png)

- [hyperchip.json](hyperchip.json)
- [hyperchip.py](hyperchip.py) 
- [hyperchip.gds](hyperchip.gds)
- [hyperchip.svg](hyperchip.svg)

```
pip install gdsfactory segno pyyaml numpy
python hyperchip.py
```

To generate the 5x5 mm chip gds with the fractal shown in the 3d render run this:

```
python build_gds.py hyperchip-5x5.yaml
```

Install Blender if you want to do the 3d renders, and then run:

```
python export_chip_3d.py hyperchip-5x5.yaml -o chip_3d_hyperchip
```

Then in a regular command prompt run 

```
blender --background --python render_chips_blender.py -- render-hyperchip-blender.yaml
```


