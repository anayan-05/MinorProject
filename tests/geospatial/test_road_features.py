"""Unit tests for spatial road-segment feature engineering using synthetic fixtures."""

from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon

from geospatial.features import road_features
from geospatial.osm.opening_hours import KOLKATA_TZ


def _make_synthetic_inputs(tmp_path: Path) -> dict[str, Path]:
    # 3 roads around (88.35, 22.55):
    # r0: LineString connected to r1 at (88.352, 22.550)
    # r1: LineString dead-end at (88.354, 22.550)
    # r2: MultiLineString separate component
    roads = gpd.GeoDataFrame(
        {
            "id": [101, 102, 103],
            "osm_type": ["way", "way", "way"],
            "highway": ["residential", "footway", "path"],
            "name": ["Street A", None, "Path C"],
            "lit": ["yes", None, "no"],
            "surface": ["asphalt", None, None],
            "sidewalk": ["both", None, None],
            "foot": ["yes", "yes", None],
            "oneway": [False, False, False],
            "bridge": [None, None, None],
            "tunnel": [None, None, None],
        },
        geometry=[
            LineString([(88.350, 22.550), (88.352, 22.550)]),
            LineString([(88.352, 22.550), (88.354, 22.550)]),
            MultiLineString(
                [
                    [(88.360, 22.560), (88.361, 22.560)],
                    [(88.361, 22.560), (88.362, 22.560)],
                ]
            ),
        ],
        crs="EPSG:4326",
    )
    roads_path = tmp_path / "roads.geojson"
    roads.to_file(roads_path, driver="GeoJSON")

    # POIs: 1 open shop near r0, 1 closed police near r0, 1 missing-hours hospital near r0,
    # 1 far-away shop (>200m from all roads)
    pois = gpd.GeoDataFrame(
        {
            "id": [1, 2, 3, 4],
            "poi_category": ["shop", "police", "hospital", "shop"],
            "opening_hours": ["Mo-Su 10:00-22:00", "Mo-Su 08:00-12:00", None, "24/7"],
        },
        geometry=[
            Point(88.351, 22.5505),
            Point(88.351, 22.5495),
            Point(88.3505, 22.550),
            Point(88.390, 22.590),
        ],
        crs="EPSG:4326",
    )
    pois_path = tmp_path / "pois.geojson"
    pois.to_file(pois_path, driver="GeoJSON")

    # Boundary containing r0, r1, r2
    poly = Polygon([(88.34, 22.54), (88.37, 22.54), (88.37, 22.57), (88.34, 22.57), (88.34, 22.54)])
    boundary = gpd.GeoDataFrame({"district": ["Kolkata"]}, geometry=[MultiPolygon([poly])], crs="EPSG:4326")
    boundary_path = tmp_path / "boundary.geojson"
    boundary.to_file(boundary_path, driver="GeoJSON")

    # Synthetic 2-band VIIRS GeoTIFF in EPSG:32645 covering roads_metric bounds
    roads_utm = roads.to_crs("EPSG:32645")
    minx, miny, maxx, maxy = roads_utm.total_bounds
    transform = from_origin(minx - 500.0, maxy + 500.0, 450.0, 450.0)
    viirs_path = tmp_path / "viirs.tif"
    band1 = np.full((10, 10), 50.0, dtype=np.float32)
    band2 = np.full((10, 10), np.nan, dtype=np.float32)  # All NoData month
    with rasterio.open(
        viirs_path,
        "w",
        driver="GTiff",
        height=10,
        width=10,
        count=2,
        dtype=np.float32,
        crs="EPSG:32645",
        transform=transform,
        nodata=np.nan,
    ) as dst:
        dst.write(band1, 1)
        dst.write(band2, 2)

    crime_csv = tmp_path / "crime.csv"
    pd.DataFrame(
        [{"year": 2023, "registered_cases_i": 1746, "crime_rate_per_lakh_r": 25.7}]
    ).to_csv(crime_csv, index=False)

    crime_meta = tmp_path / "crime_meta.json"
    crime_meta.write_text(
        json.dumps(
            {
                "reporting_geography": "Kolkata Metropolitan City",
                "report_name": "Crime in India 2023",
                "official_source": "NCRB",
                "limitations": ["Registered police cases only."],
            }
        ),
        encoding="utf-8",
    )

    return {
        "roads": roads_path,
        "pois": pois_path,
        "boundary": boundary_path,
        "viirs": viirs_path,
        "crime_csv": crime_csv,
        "crime_meta": crime_meta,
    }


class TestRoadFeatures(unittest.TestCase):
    def test_build_and_export_features_with_valid_viirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            paths = _make_synthetic_inputs(tmp_path)
            eta = dt.datetime(2025, 1, 6, 15, 0, tzinfo=KOLKATA_TZ)
            out_dir = tmp_path / "out"

            res = road_features.export_road_features(
                output_dir=out_dir,
                eta=eta,
                viirs_month=1,
                roads_path=paths["roads"],
                pois_path=paths["pois"],
                viirs_tif_path=paths["viirs"],
                crime_annual_path=paths["crime_csv"],
                crime_metadata_path=paths["crime_meta"],
                boundary_path=paths["boundary"],
                poi_buffer_m=200.0,
            )

            self.assertEqual(res["feature_count"], 3)
            gdf = gpd.read_file(res["geojson_path"])
            self.assertEqual(gdf.crs.to_epsg(), 4326)
            self.assertEqual(list(gdf["segment_id"]), ["way:101:0", "way:102:0", "way:103:0"])
            self.assertTrue((gdf["length_m"] > 100.0).all())

            # r0 has 3 nearby POIs (shop open, police closed, hospital unknown)
            r0 = gdf.iloc[0]
            self.assertEqual(int(r0["poi_count_total"]), 3)
            self.assertEqual(int(r0["poi_count_shop"]), 1)
            self.assertEqual(int(r0["poi_count_police"]), 1)
            self.assertEqual(int(r0["poi_count_hospital"]), 1)
            self.assertEqual(int(r0["poi_open_count"]), 1)
            self.assertEqual(int(r0["poi_closed_count"]), 1)
            self.assertEqual(int(r0["poi_unknown_count"]), 1)
            self.assertAlmostEqual(float(r0["poi_hours_coverage_ratio"]), 2 / 3, places=4)

            # r2 (MultiLineString) has 0 nearby POIs -> coverage ratio is null/NaN
            r2 = gdf.iloc[2]
            self.assertEqual(int(r2["poi_count_total"]), 0)
            self.assertTrue(pd.isna(r2["poi_hours_coverage_ratio"]))

            # Connectivity: r0 connects to r1 at one end (degree 2) and dead-ends at other (degree 1)
            self.assertEqual(int(r0["min_endpoint_degree"]), 1)
            self.assertEqual(int(r0["max_endpoint_degree"]), 2)
            self.assertTrue(bool(r0["is_dead_end"]))
            self.assertEqual(int(r0["adjacent_segment_count"]), 1)

            # VIIRS band 1 is 50.0
            self.assertTrue(bool(r0["viirs_has_valid_data"]))
            self.assertAlmostEqual(float(r0["viirs_radiance_mean"]), 50.0, places=4)
            self.assertGreaterEqual(int(r0["viirs_valid_pixel_count"]), 1)

            # Crime context must NOT be on road rows, only in metadata JSON
            self.assertFalse(any("crime" in c.lower() for c in gdf.columns))
            meta = json.loads(res["metadata_path"].read_text(encoding="utf-8"))
            self.assertEqual(meta["city_crime_context"]["spatial_granularity"], "metropolitan_city")

    def test_viirs_nodata_month_preserved_as_null(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            paths = _make_synthetic_inputs(tmp_path)
            eta = dt.datetime(2025, 7, 6, 15, 0, tzinfo=KOLKATA_TZ)
            gdf = road_features.build_road_safety_features(
                roads_path=paths["roads"],
                pois_path=paths["pois"],
                eta=eta,
                viirs_tif_path=paths["viirs"],
                viirs_month=2,
                boundary_path=paths["boundary"],
            )
            self.assertFalse(bool(gdf["viirs_has_valid_data"].any()))
            self.assertTrue(gdf["viirs_radiance_mean"].isna().all())
            self.assertTrue((gdf["viirs_valid_pixel_count"] == 0).all())

    def test_naive_eta_and_missing_inputs_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            paths = _make_synthetic_inputs(tmp_path)
            with self.assertRaises(ValueError):
                road_features.build_road_safety_features(
                    roads_path=paths["roads"],
                    pois_path=paths["pois"],
                    eta=dt.datetime(2025, 1, 6, 15, 0),
                    viirs_tif_path=paths["viirs"],
                    viirs_month=1,
                )
            with self.assertRaises(ValueError):
                road_features.build_road_safety_features(
                    roads_path=paths["roads"],
                    pois_path=paths["pois"],
                    eta=dt.datetime(2025, 1, 6, 15, 0, tzinfo=KOLKATA_TZ),
                    viirs_tif_path=paths["viirs"],
                    viirs_month=13,
                )
            with self.assertRaises(FileNotFoundError):
                road_features.build_road_safety_features(
                    roads_path=tmp_path / "missing.geojson",
                    pois_path=paths["pois"],
                    eta=dt.datetime(2025, 1, 6, 15, 0, tzinfo=KOLKATA_TZ),
                    viirs_tif_path=paths["viirs"],
                    viirs_month=1,
                )


if __name__ == "__main__":
    unittest.main()
