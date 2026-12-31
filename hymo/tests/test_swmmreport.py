import os
from io import StringIO

import pandas as pd
import pandas.testing as pdtest
import pytest

from hymo import SWMMReportFile
from .utils import data_path

class base_ReportFileMixin(object):
    def teardown_method(self):
        None

    def test_attributes(self):
        assert hasattr(self.rpt, 'path')
        assert isinstance(self.rpt.path, str)

        assert hasattr(self.rpt, 'orig_file')
        assert isinstance(self.rpt.orig_file, list)

        assert hasattr(self.rpt, 'subcatchment_runoff_results')
        assert isinstance(self.rpt.subcatchment_runoff_results, pd.DataFrame)

        assert hasattr(self.rpt, 'node_depth_results')
        assert isinstance(self.rpt.node_depth_results, pd.DataFrame)

        assert hasattr(self.rpt, 'node_inflow_results')
        assert isinstance(self.rpt.node_inflow_results, pd.DataFrame)

        assert hasattr(self.rpt, 'node_surcharge_results')
        assert isinstance(self.rpt.node_surcharge_results, pd.DataFrame)
        
        assert hasattr(self.rpt, 'node_flooding_results')
        assert isinstance(self.rpt.node_flooding_results, pd.DataFrame)

        assert hasattr(self.rpt, 'storage_volume_results')
        assert isinstance(self.rpt.storage_volume_results, pd.DataFrame)

        assert hasattr(self.rpt, 'outfall_loading_results')
        assert isinstance(self.rpt.outfall_loading_results, pd.DataFrame)

        assert hasattr(self.rpt, 'link_flow_results')
        assert isinstance(self.rpt.link_flow_results, pd.DataFrame)

        assert hasattr(self.rpt, 'flow_classification_results')
        assert isinstance(self.rpt.flow_classification_results, pd.DataFrame)
       
        assert hasattr(self.rpt, 'conduit_surcharge_results')
        assert isinstance(self.rpt.conduit_surcharge_results, pd.DataFrame)


class Test_ReportFile(base_ReportFileMixin):
    def setup_method(self):
        # TODO
        # subcatchment results
        # pollutants

        self.known_path = data_path(os.path.join('swmm', 'test_rpt.rpt'))
        self.node_surcharge_file = data_path(os.path.join('swmm', 'test_node_surcharge_data.csv'))
        self.node_depth_file = data_path(os.path.join('swmm', 'test_node_depth_data.csv'))
        self.node_inflow_file = data_path(os.path.join('swmm', 'test_node_inflow_data.csv'))
        self.node_flooding_file = data_path(os.path.join('swmm', 'test_node_flooding_data.csv'))
        self.storage_volume_file = data_path(os.path.join('swmm', 'test_storage_volume_data.csv'))
        self.outfall_loading_file = data_path(os.path.join('swmm', 'test_outfall_loading_data.csv'))
        self.link_flow_file = data_path(os.path.join('swmm', 'test_link_flow_data.csv'))
        self.flow_classification_file = data_path(os.path.join('swmm', 'test_flow_classification_data.csv'))
        self.conduit_surcharge_file = data_path(os.path.join('swmm', 'test_conduit_surcharge_data.csv'))

        self.rpt = SWMMReportFile(self.known_path)

        self.known_node_surcharge_results = pd.read_csv(
            self.node_surcharge_file, index_col=[0])
        self.known_node_depth_results = pd.read_csv(
            self.node_depth_file, index_col=[0])
        self.known_node_inflow_results = pd.read_csv(
            self.node_inflow_file, index_col=[0])
        self.known_node_flooding_results = pd.read_csv(
            self.node_flooding_file, index_col=[0])
        self.known_storage_volume_results = pd.read_csv(
            self.storage_volume_file, index_col=[0])
        self.known_outfall_loading_results = pd.read_csv(
            self.outfall_loading_file, index_col=[0])
        self.known_link_flow_results = pd.read_csv(
            self.link_flow_file, index_col=[0])
        self.known_flow_classification_results = pd.read_csv(
            self.flow_classification_file, index_col=[0])
        self.known_conduit_surcharge_results = pd.read_csv(
            self.conduit_surcharge_file, index_col=[0])


    def test_node_depth_results(self):
        pdtest.assert_frame_equal(
            self.rpt.node_depth_results,
            self.known_node_depth_results
        )

    def test_node_surcharge_results(self):
        pdtest.assert_frame_equal(
            self.rpt.node_surcharge_results,
            self.known_node_surcharge_results
        )

    @pytest.mark.parametrize(
        "section, message, result",
        [
            ("Node Surcharge Summary", "No nodes were surcharged.", "node_surcharge_results"),
            ("Node Flooding Summary", "No nodes were flooded.", "node_flooding_results"),
            ("Conduit Surcharge Summary", "No conduits were surcharged.", "conduit_surcharge_results"),
        ],
    )
    def test_empty_summary(self, section, message, result):
        # SWMM replaces the entire table, including its headings, with one line.
        lines = self.rpt.orig_file.copy()
        start = lines.index("  " + section + "\n") + 3
        end = lines.index("  \n", start)
        lines[start:end] = ["  " + message + "\n"]
        report = SWMMReportFile(StringIO("".join(lines)))

        empty = getattr(report, result)
        populated = getattr(self.rpt, result)
        assert empty.empty
        assert empty.index.name == populated.index.name
        pdtest.assert_index_equal(empty.columns, populated.columns)
        pdtest.assert_frame_equal(report.storage_volume_results, self.rpt.storage_volume_results)

    def test_node_inflow_results(self):
        pdtest.assert_frame_equal(
            self.rpt.node_inflow_results,
            self.known_node_inflow_results
        )
    
    def test_node_flooding_results(self):
        pdtest.assert_frame_equal(
            self.rpt.node_flooding_results,
            self.known_node_flooding_results
        )

    def test_storage_volume_results(self):
        pdtest.assert_frame_equal(
            self.rpt.storage_volume_results,
            self.known_storage_volume_results
        )
    def test_outfall_loading_results(self):
        pdtest.assert_frame_equal(
            self.rpt.outfall_loading_results,
            self.known_outfall_loading_results
        )
    def test_link_flow_results(self):
        pdtest.assert_frame_equal(
            self.rpt.link_flow_results,
            self.known_link_flow_results
        )
    def test_flow_classification_results(self):
        pdtest.assert_frame_equal(
            self.rpt.flow_classification_results,
            self.known_flow_classification_results
        )
    def test_conduit_surcharge_results(self):
        pdtest.assert_frame_equal(
            self.rpt.conduit_surcharge_results,
            self.known_conduit_surcharge_results
        )

    def test_runoff_quantity_continuity_is_empty_when_runoff_is_disabled(self):
        continuity = self.rpt.runoff_quantity_continuity

        assert continuity.empty
        assert continuity.columns.tolist() == ["Volume_acre_feet", "Depth_inches"]

    def test_flow_routing_continuity(self):
        continuity = self.rpt.flow_routing_continuity

        assert continuity.shape == (12, 2)
        assert continuity.loc["External_Inflow", "Volume_acre_feet"] == "434.488"
        assert continuity.loc["External_Inflow", "Depth_inches"] == "141.584"
        assert continuity.loc["Continuity_Error_pcnt", "Volume_acre_feet"] == "-0.733"
        assert continuity.loc["Continuity_Error_pcnt", "Depth_inches"] == "-0.733"
