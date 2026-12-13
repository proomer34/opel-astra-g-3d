# Opel Astra G Caravan (2003) — Interactive 3D Model
A Blender model and a Three.js/Vite viewer for exploring the Astra G Caravan, including bodywork, interior, engine bay, engine, and chassis. This is a fan-made visualization, not official service documentation. Dimensions, component placement, and procedures must not be used as repair specifications.

## Viewer
```sh
cd app
npm ci
npm run dev
```
The browser viewer loads the GLB meshes from app/public/models and uses the accompanying part data. Source photographs, scraped manuals, private working files, and credential material are not included.

## Attribution and licenses
Base body and wheels: [Opel Astra G Caravan 2000](https://www.thingiverse.com/thing:2807229) by **Saintsrider**, under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). The base was scaled and adapted, and a separated hood and other parts were added. CC BY 3.0 attribution is preserved for the source meshes and their derivatives. See [asset attribution](blender/STL_LICENSE_CC-BY.txt).

Original code is available under the [MIT License](LICENSE). The MIT license does not apply to third-party assets. Opel and its marks belong to their respective owners; this project is not affiliated with Opel.

The public model omits license-plate geometry and image textures for privacy. Blender source and cleaned GLB exports are included.
