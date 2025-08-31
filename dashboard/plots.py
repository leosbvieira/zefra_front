from .metrics import PreprocessExtratoAndCotas
import plotly.express as px
import plotly.graph_objects as go
import numpy as np


class PieChart:

    def __init__(self, x_values, name, annotation, title):
        self.x_values = x_values
        self.name = name
        self.annotation = annotation
        self.title = title

    def pie_chart(self, color=None):

        pie = go.Pie(
            labels=self.name, 
            values=self.x_values,
            hoverinfo='label+percent+value',   
            text=self.annotation,    
            # textinfo='none',  
            marker=dict(colors=['#C2CAE8', '#8380B6', '#111D4A']), 
            insidetextorientation='radial',
            hovertext=self.annotation,
            textposition='outside'
        )

        fig = go.Figure([pie])

        fig.update_layout(
            title={
                'text': self.title,
                'y':0.9,
                'x':0.5,
                'xanchor': 'center',
                'yanchor': 'top'
            }
        )

        return fig
    
    def plot_to_json(self):

        fig = go.Figure(self.pie_chart())
        json_fig = fig.to_json()    
        
        return json_fig

class ChartPlot:

    def __init__(self, x_values: list, y_values: list, title: str, x_label: str, y_label: str, names: list, kind: list, type: str = 'normal', secondary_y: bool = False, secondary_title: str = None, legend_position: float = 1.08):
        self.x_values_list = x_values
        self.y_values_list = y_values
        self.title = title
        self.x_label = x_label
        self.y_label = y_label
        self.names_list = names
        self.kind = kind
        self.type = type
        self.secondary_y = secondary_y
        self.secondary_title = secondary_title
        self.legend_position = legend_position

    def plot_to_json(self):
        # Initialize figure
        fig = go.Figure()

        # Iterate over the datasets
        for idx, (x_values, y_values, name, kind) in enumerate(zip(self.x_values_list, self.y_values_list, self.names_list, self.kind)):
            color = '#FF7F7F' if idx == 1 else None  # Example color choice

            if kind == 'line':
                fig.add_trace(go.Scatter(
                    x=x_values,
                    y=y_values,
                    mode='lines',
                    name=name,
                    line=dict(color=color),
                    yaxis='y2' if self.secondary_y and idx == 1 else 'y1'
                ))
            elif kind == 'bar':
                fig.add_trace(go.Bar(
                    x=x_values,
                    y=y_values,
                    name=name,
                    marker=dict(color=color),
                    yaxis='y2' if self.secondary_y and idx == 1 else 'y1'
                ))

        # Configure layout with potentially two Y-axes
        yaxis_config = dict(title=self.y_label)
        layout_config = {
            'title': self.title,
            'xaxis': dict(title=self.x_label, showgrid=False),
            'yaxis': yaxis_config,
            'plot_bgcolor': '#F0F0F0',
            'legend': dict(
                x=0.5, 
                y=self.legend_position,
                xanchor='center', 
                yanchor='top',
                orientation='h'
            )
        }

        if self.secondary_y:
            layout_config['yaxis2'] = dict(
                title=self.secondary_title,
                overlaying='y',
                side='right',
                showgrid=False
            )

        fig.update_layout(**layout_config)

        if self.type == 'percent':
            fig.update_yaxes(tickformat=".2%")
            if self.secondary_y:
                fig.update_yaxes(tickformat=".2%", secondary_y=True)

        return fig.to_json()


# class ChartPlot:

#     def __init__(self, x_values: list, y_values: list, title: str, x_label: str, y_label: str, names: list, kind: list, type: str = 'normal', secondary_y: bool = False):
        
#         self.x_values_list = x_values
#         self.y_values_list = y_values
#         self.title = title
#         self.x_label = x_label
#         self.y_label = y_label
#         self.names_list = names
#         self.kind = kind
#         self.type = type
#         self.secondary_y = secondary_y

#     def line_plot(self, x_values, y_values, name, mode='lines', color=None):
    
#         fig = go.Line(
#             x=x_values, 
#             y=y_values,
#             mode=mode,
#             name=name,
#             line=dict(color=color),
#             yaxis='y2' if self.secondary_y else None
#             )

#         return fig
    
#     def bar_plot(self, x_values, y_values, name, color=None):

#         fig = go.Bar(
#             x=x_values,
#             y=y_values,
#             name=name,
#             marker=dict(color=color),
#             yaxis='y2' if self.secondary_y else None       
#         )

#         return fig

#     def plot_to_json(self):
        
#         figs_list = []

#         for idx, (x_values, y_values, name, kind) in enumerate(zip(self.x_values_list, self.y_values_list, self.names_list, self.kind)):

#             color = '#FF7F7F' if idx == 1 else None

#             if kind == 'line':
#                 fig = self.line_plot(x_values, y_values, name, color=color)
#             elif kind == 'bar':
#                 fig = self.bar_plot(x_values, y_values, name, color=color)
                
#             figs_list.append(fig)

#         if self.type == 'normal':
#             layout = go.Layout(
#                 title=self.title,
#                 xaxis=dict(
#                     title=self.x_label,
#                     showgrid=False
#                 ),
#                 yaxis=dict(title=self.y_label),
#                 plot_bgcolor='#F0F0F0'
#             )

#         elif self.type == 'percent':
#             layout = go.Layout(
#                 title=self.title,
#                 xaxis=dict(
#                     title=self.x_label,
#                     showgrid=False
#                 ),
#                 yaxis=dict(
#                     title=self.y_label,
#                     tickformat=".2%"
#                 ),
#                 plot_bgcolor='#F0F0F0'
#             )
            
#             if self.secondary_y:
#                 layout['yaxis2'] = dict(
#                     title='Secondary Y-axis',
#                     overlaying='y',
#                     side='right',
#                     showgrid=False
#                 )

#         fig = go.Figure(figs_list, layout=layout)
#         json_fig = fig.to_json()    
        
#         return json_fig
    

def ecdf(data):
    """Compute ECDF for a one-dimensional array of measurements."""
    # Number of data points: n
    n = len(data)

    # x-data for the ECDF: x
    x = np.sort(data)

    # y-data for the ECDF: y
    y = np.arange(1, n+1) / n

    return x, y