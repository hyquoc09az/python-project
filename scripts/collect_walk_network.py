"""Download the OSM walking network inside the bundled HCMC administrative boundary."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import osmnx as ox
from shapely import make_valid
from shapely.geometry import shape


def main():
    data = Path(__file__).resolve().parents[1] / "data" / "hcm_transit"
    boundary = shape(json.loads((data / "admin_boundary.geojson").read_text("utf-8"))["geometry"])
    if not boundary.is_valid:
        boundary = make_valid(boundary)
    ox.settings.cache_folder = data / ".overpass_cache"
    graph = ox.graph_from_polygon(boundary, network_type="walk", retain_all=True)
    if not graph.number_of_edges():
        raise ValueError("Overpass returned an empty walking network")
    with TemporaryDirectory(dir=data) as tmp:
        target = Path(tmp) / "walk_city.graphml"
        ox.save_graphml(graph, filepath=target)
        target.replace(data / target.name)
    print(f"{graph.number_of_nodes()} nodes, {graph.number_of_edges()} directed edges")


if __name__ == "__main__":
    main()
