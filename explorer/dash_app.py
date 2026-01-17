from dash import Dash, Input, Output, State, html
from dash.exceptions import PreventUpdate
import dash_mantine_components as dmc

from explorer.ee.db_connections.utils import default_db_connection
from explorer.models import Query


def _query_options():
    return [
        {"label": query.title, "value": str(query.id)}
        for query in Query.objects.all().order_by("title")
    ]


def _initial_query_state():
    query = Query.objects.all().order_by("title").first()
    if not query:
        return "", ""
    return str(query.id), query.sql


def _build_results(result):
    if not result.headers:
        return dmc.Text("No results returned.")

    header_row = html.Tr([html.Th(h) for h in result.header_strings])
    body_rows = [
        html.Tr([html.Td(cell) for cell in row])
        for row in result.data
    ]
    return dmc.Stack(
        [
            dmc.Text(f"Duration: {result.duration:.2f} ms"),
            dmc.Table(
                [html.Thead(header_row), html.Tbody(body_rows)],
                striped=True,
                highlightOnHover=True,
                withTableBorder=True,
                withColumnBorders=True,
            ),
        ],
        gap="sm",
    )


def create_dash_app():
    query_id, sql = _initial_query_state()
    app = Dash(__name__, external_stylesheets=[dmc.styles.ALL], use_async=False)

    app.layout = dmc.MantineProvider(
        children=dmc.Container(
            size="xl",
            py="lg",
            children=dmc.Stack(
                [
                    dmc.Title("SQL Explorer Dash", order=2),
                    dmc.Select(
                        id="dash-query-select",
                        label="Saved Queries",
                        data=_query_options(),
                        value=query_id or None,
                        searchable=True,
                        clearable=True,
                    ),
                    dmc.Textarea(
                        id="dash-sql-input",
                        label="SQL",
                        value=sql,
                        minRows=6,
                        autosize=True,
                    ),
                    dmc.Button("Run Query", id="dash-run-query", color="blue"),
                    html.Div(id="dash-error"),
                    html.Div(id="dash-results"),
                ],
                gap="md",
            ),
        ),
    )

    @app.callback(
        Output("dash-sql-input", "value"),
        Input("dash-query-select", "value"),
    )
    def load_sql(query_id_value):
        if not query_id_value:
            return ""
        query = Query.objects.get(id=int(query_id_value))
        return query.sql

    @app.callback(
        Output("dash-results", "children"),
        Output("dash-error", "children"),
        Input("dash-run-query", "n_clicks"),
        State("dash-query-select", "value"),
        State("dash-sql-input", "value"),
    )
    def run_query(n_clicks, query_id_value, sql_value):
        if not n_clicks:
            raise PreventUpdate
        if not sql_value:
            return None, dmc.Alert("Provide SQL to run.", color="yellow")

        existing_query = None
        if query_id_value:
            existing_query = Query.objects.filter(id=int(query_id_value)).first()
        if existing_query:
            query = Query(
                title=existing_query.title,
                sql=sql_value,
                database_connection=existing_query.database_connection,
            )
        else:
            query = Query(
                title="Ad hoc",
                sql=sql_value,
                database_connection=default_db_connection(),
            )

        try:
            result = query.execute()
        except Exception as exc:
            return None, dmc.Alert(str(exc), color="red")

        return _build_results(result), None

    return app
