# [hyperchip](https://github.com/lafefspietz/hyperchip)

[Microchips](https://en.wikipedia.org/wiki/Integrated_circuit) as [hypertext](https://en.wikipedia.org/wiki/Hypertext) using [qrcodes](https://en.wikipedia.org/wiki/QR_code) of a [zenodo](https://en.wikipedia.org/wiki/Zenodo) [doi](https://en.wikipedia.org/wiki/Digital_object_identifier) which points back to this repository. A collection of [free software](https://en.wikipedia.org/wiki/Free_and_open-source_software) creates [gds files](https://en.wikipedia.org/wiki/GDSII) which can be used in the design of microchips.

This repository represents a system of files designed to be replicated freely, to link any given microfabricated device with a permanent global DOI the metadata of which points to the live data on the project, including live physical instances of a design or technology.

![hyperchip.svg](hyperchip.svg)

![hyperchip.png](hyperchip.png)

In Miniforge, the first time, to set up, run 

```
conda create -n gdsf -c conda-forge python=3.12 numpy scipy shapely gdstk pyyaml matplotlib klayout -y
conda activate gdsf
pip install gdsfactory segno
```


Once that is set up run 

```
cd c:\local-web-server\Apache\htdocs\hyperchip
conda activate gdsf
python hyperchip.py
python build_gds.py hyperchip.yaml
python export_chip_3d.py hyperchip.yaml -o chip_3d_hyperchip
```

Then in a regular command prompt run 

```
blender --background --python render_chips_blender.py -- render_hyperchip_blender.yaml
```

- [hyperchip.json](hyperchip.json)
- [hyperchip.py](hyperchip.py) 
- [hyperchip.gds](hyperchip.gds)
- [hyperchip.svg](hyperchip.svg)
- [hyperchip.yaml](hyperchip.yaml)
- [build_gds.py](build_gds.py)
- [hyperchip-5x5.gds](hyperchip-5x5.gds)
- [export_chip_3d.py](export_chip_3d.py)
- [render_chips_blender.py](render_chips_blender.py)
- [render_hyperchip_blender.yaml](render_hyperchip_blender.yaml)
- [hyperchip.png](hyperchip.png)

