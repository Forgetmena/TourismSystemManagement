# Offline Beijing map data

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The three JSON files are a derived database distributed under the [Open Data Commons Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The source extract is [Beijing, Geofabrik](https://download.geofabrik.de/asia/china/beijing.html), snapshot beijing-261216.osm.pbf, SHA-256 d564fe0584a93b5a4a209fe461f18e29b83eab1f524c209bfd4180b3c40b7d06.

Site 221 uses way 279303636, site 222 uses way 1330709889, and site 223 uses way 29228773. Reproduce with Python, osmium and shapely by running `python source_code/tools/osm_extract.py beijing-261216.osm.pbf`. Runtime uses the JSON files directly and needs no OSM network access.

The importer keeps the largest connected walkable component inside each buffered boundary. Coordinates are projected to a local north-up grid. Lengths are in metres. Building and amenity references are assigned to nearby graph vertices with an offset of at most 45 metres. This omits unmapped paths and entrance connections. Cycling permissions are simplified from tags, the park shuttle corridor and congestion are simulated. These files do not represent live navigation or a complete inventory.

Each node stores OSM node ID and local x,y. Named nodes additionally store name, category, original feature ID, offset in metres and the original projected point. Each directed edge stores endpoint array indices, length, OSM way ID, optional vehicle and highway class. The program uses its own routing algorithms.
