from odoo import models


class ReportXlsxAbstract(models.AbstractModel):
    _inherit = "report.report_xlsx.abstract"

    def _eval(self, val, render_space):

        # Set default for analytic_distribution if not provided
        render_space.setdefault("analytic_distribution", {})

        try:
            # Attempt to evaluate the expression
            result = eval(val, render_space)  # pylint: disable=W0123,W8112
        except KeyError as e:
            # Print the error message and the contents of render_space for debugging
            print(f"KeyError: {e}. Render space contents: {render_space}")
            return ""  # Return None or a default value in case of error
        except Exception as e:
            # Catch any other exceptions and print the message
            print(f"An unexpected error occurred: {e}")
            return ""  # Return None or a default value in case of error

        result = super()._eval(val, render_space)

        return result
