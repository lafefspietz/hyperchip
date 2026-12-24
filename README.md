# [hyperchip](https://github.com/lafefspietz/hyperchip)

Microchips as hypertext

![hyperchip.svg](hyperchip.svg)

![hyperchip.png](hyperchip.png)


in miniforge, run 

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

